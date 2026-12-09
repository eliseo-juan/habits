from datetime import UTC, date, datetime, time, timedelta

from app.services.rules import (
    DayLog,
    DayStatus,
    HabitTimeline,
    Schedule,
    day_status,
    day_statuses,
    frozen_days,
    logical_date,
    settled_date,
    summarize,
    today_entry,
)

MON = date(2026, 11, 2)


def daily(effective_from=date(2026, 1, 1), times_per_day=1):
    return Schedule(effective_from=effective_from, type="daily", times_per_day=times_per_day)


def weekdays(*days, effective_from=date(2026, 1, 1)):
    return Schedule(effective_from=effective_from, type="weekdays", weekdays=frozenset(days))


def per_week(target, effective_from=date(2026, 1, 1)):
    return Schedule(
        effective_from=effective_from,
        type="times_per_period",
        period_unit="week",
        period_target=target,
    )


def timeline(
    schedules, logs=None, start=date(2026, 1, 1), end=None, stats_start=None, freeze=(0, 0)
):
    return HabitTimeline(
        freeze_every=freeze[0],
        freeze_max=freeze[1],
        start_date=start,
        end_date=end,
        stats_start_date=stats_start,
        schedules=tuple(schedules),
        logs=logs or {},
    )


def done(n=1):
    return DayLog(done_count=n, skipped=False)


SKIP = DayLog(done_count=0, skipped=True)


def test_twice_a_day_needs_two_marks():
    h = timeline([daily(times_per_day=2)], {MON: done(1)})
    assert day_status(h, MON, today=MON) is DayStatus.PENDING
    assert day_status(h, MON, today=MON + timedelta(days=1)) is DayStatus.FAILED

    h = timeline([daily(times_per_day=2)], {MON: done(2)})
    assert day_status(h, MON, today=MON) is DayStatus.DONE


def test_weekdays_off_day_is_not_due_and_not_a_failure():
    h = timeline([weekdays(0, 2, 4)])
    tuesday = MON + timedelta(days=1)
    assert day_status(h, tuesday, today=MON + timedelta(days=7)) is DayStatus.NOT_DUE
    stats = summarize(h, MON, MON + timedelta(days=6), today=MON + timedelta(days=7))
    assert stats.failed == 3
    assert stats.done == 0


def test_times_per_week_leaves_today_after_target_and_short_week_fails():
    logs = {MON: done(), MON + timedelta(days=1): done(), MON + timedelta(days=2): done()}
    h = timeline([per_week(3)], logs)
    wednesday, thursday = MON + timedelta(days=2), MON + timedelta(days=3)
    assert today_entry(h, wednesday).due
    assert today_entry(h, wednesday).period_done == 3
    assert not today_entry(h, thursday).due

    short = timeline([per_week(3)], {MON: done(), MON + timedelta(days=1): done()})
    assert today_entry(short, thursday).due
    open_week = summarize(short, MON, MON + timedelta(days=6), today=thursday)
    assert open_week.failed == 0
    closed_week = summarize(short, MON, MON + timedelta(days=6), today=MON + timedelta(days=7))
    assert closed_week.failed == 1
    assert closed_week.done == 0


def test_skipped_day_keeps_streak_and_percentage():
    logs = {MON: done(), MON + timedelta(days=1): SKIP, MON + timedelta(days=2): done()}
    h = timeline([daily()], logs, start=MON)
    stats = summarize(h, MON, MON + timedelta(days=2), today=MON + timedelta(days=2))
    assert stats.percentage == 100.0
    assert stats.current_streak == 2
    assert stats.skipped == 1


def test_moving_stats_start_changes_stats_without_touching_logs():
    logs = {MON + timedelta(days=2): done(), MON + timedelta(days=3): done()}
    end = MON + timedelta(days=3)
    full = timeline([daily()], logs, start=MON)
    assert summarize(full, MON, end, today=end).percentage == 50.0

    moved = timeline([daily()], logs, start=MON, stats_start=MON + timedelta(days=2))
    stats = summarize(moved, MON, end, today=end)
    assert stats.percentage == 100.0
    assert stats.current_streak == 2
    assert moved.logs == logs


def test_new_schedule_from_past_date_keeps_logs():
    logs = {MON: done(), MON + timedelta(days=1): done()}
    h = timeline([daily(), weekdays(0, effective_from=MON)], logs)
    assert h.logs == logs
    tuesday = MON + timedelta(days=1)
    assert day_status(h, tuesday, today=MON + timedelta(days=7)) is DayStatus.DONE
    stats = summarize(h, MON, MON + timedelta(days=6), today=MON + timedelta(days=7))
    assert stats.done == 1
    assert stats.failed == 0


def test_log_after_midnight_belongs_to_new_day():
    madrid_0030 = datetime(2026, 11, 9, 23, 30, tzinfo=UTC)
    assert logical_date(madrid_0030, "Europe/Madrid", time(0, 0)) == date(2026, 11, 10)


def test_cutoff_after_midnight_keeps_previous_day():
    madrid_0030 = datetime(2026, 11, 9, 23, 30, tzinfo=UTC)
    assert logical_date(madrid_0030, "Europe/Madrid", time(3, 0)) == date(2026, 11, 9)


def test_today_pending_is_not_a_failure():
    h = timeline([daily()], {MON: done()}, start=MON)
    tuesday = MON + timedelta(days=1)
    stats = summarize(h, MON, tuesday, today=tuesday)
    assert stats.percentage == 100.0
    assert stats.current_streak == 1


def test_failure_breaks_streak_and_best_streak_is_kept():
    logs = {MON: done(), MON + timedelta(days=1): done(), MON + timedelta(days=3): done()}
    h = timeline([daily()], logs, start=MON)
    stats = summarize(h, MON, MON + timedelta(days=3), today=MON + timedelta(days=3))
    assert stats.current_streak == 1
    assert stats.best_streak == 2
    assert stats.percentage == 75.0


def test_days_outside_start_and_end_are_not_due():
    h = timeline([daily()], start=MON, end=MON + timedelta(days=1))
    assert (
        day_status(h, MON - timedelta(days=1), today=MON + timedelta(days=5)) is DayStatus.NOT_DUE
    )
    assert (
        day_status(h, MON + timedelta(days=2), today=MON + timedelta(days=5)) is DayStatus.NOT_DUE
    )
    assert (
        summarize(
            h, MON - timedelta(days=3), MON + timedelta(days=5), today=MON + timedelta(days=5)
        ).failed
        == 2
    )


def test_week_periods_start_on_monday_and_count_streaks():
    logs = {}
    for week in range(3):
        for day in range(2):
            logs[MON + timedelta(days=7 * week + day)] = done()
    h = timeline([per_week(2)], logs, start=MON)
    today = MON + timedelta(days=21)
    stats = summarize(h, MON, today, today=today)
    assert stats.done == 3
    assert stats.current_streak == 3
    assert stats.percentage == 100.0


def test_future_days_are_pending_not_failed():
    h = timeline([daily()], start=MON)
    assert day_status(h, MON + timedelta(days=3), today=MON) is DayStatus.PENDING
    assert summarize(h, MON, MON + timedelta(days=6), today=MON).percentage is None


def limit(schedules, logs=None, start=date(2026, 1, 1)):
    return HabitTimeline(
        start_date=start,
        end_date=None,
        stats_start_date=None,
        schedules=tuple(schedules),
        logs=logs or {},
        kind="limit",
    )


def test_limit_daily_clean_day_succeeds_and_doing_it_fails():
    tuesday = MON + timedelta(days=1)
    h = limit([daily()], {MON: done()}, start=MON)
    assert day_status(h, MON, today=tuesday) is DayStatus.FAILED
    assert day_status(h, tuesday, today=tuesday + timedelta(days=1)) is DayStatus.DONE
    assert day_status(h, tuesday, today=tuesday) is DayStatus.PENDING


def test_limit_daily_streak_counts_clean_days():
    thursday = MON + timedelta(days=3)
    h = limit([daily()], {MON: done()}, start=MON)
    stats = summarize(h, MON, thursday, today=thursday)
    assert stats.done == 2
    assert stats.failed == 1
    assert stats.current_streak == 2


def test_limit_per_week_allows_slips_up_to_the_allowance():
    logs = {MON: done(), MON + timedelta(days=3): done()}
    h = limit([per_week(2)], logs, start=MON)
    next_monday = MON + timedelta(days=7)
    assert day_status(h, MON, today=next_monday) is DayStatus.SLIPPED
    assert day_status(h, MON + timedelta(days=1), today=next_monday) is DayStatus.DONE
    stats = summarize(h, MON, MON + timedelta(days=6), today=next_monday)
    assert stats.done == 1
    assert stats.failed == 0


def test_limit_per_week_fails_as_soon_as_it_goes_over():
    wednesday = MON + timedelta(days=2)
    logs = {MON: done(), MON + timedelta(days=1): done(), wednesday: done()}
    h = limit([per_week(2)], logs, start=MON)
    assert day_status(h, MON + timedelta(days=1), today=wednesday) is DayStatus.SLIPPED
    assert day_status(h, wednesday, today=wednesday) is DayStatus.FAILED
    stats = summarize(h, MON, MON + timedelta(days=6), today=wednesday)
    assert stats.failed == 1


def test_limit_per_week_open_week_within_allowance_is_pending():
    wednesday = MON + timedelta(days=2)
    h = limit([per_week(1)], {MON: done()}, start=MON)
    stats = summarize(h, MON, MON + timedelta(days=6), today=wednesday)
    assert stats.percentage is None
    entry = today_entry(h, wednesday)
    assert entry.due
    assert entry.status is DayStatus.PENDING
    assert (entry.period_done, entry.period_target) == (1, 1)


def test_limit_per_week_stays_due_after_the_allowance_is_used():
    h = limit([per_week(1)], {MON: done()}, start=MON)
    assert today_entry(h, MON + timedelta(days=1)).due


def test_limit_skipped_day_does_not_count():
    h = limit([daily()], {MON: SKIP}, start=MON)
    assert day_status(h, MON, today=MON + timedelta(days=1)) is DayStatus.SKIPPED


def test_week_cut_short_by_the_start_does_not_fail_when_missed():
    thursday = MON + timedelta(days=3)
    next_monday = MON + timedelta(days=7)
    logs = {thursday: done(), thursday + timedelta(days=1): done()}
    logs |= {next_monday + timedelta(days=d): done() for d in range(4)}
    h = timeline([per_week(4)], logs, start=thursday)
    today = next_monday + timedelta(days=7)
    stats = summarize(h, MON, today - timedelta(days=1), today=today)
    assert (stats.done, stats.failed) == (1, 0)
    assert stats.current_streak == 1


def test_week_cut_short_by_the_stats_start_does_not_fail_when_missed():
    thursday = MON + timedelta(days=3)
    h = timeline([per_week(4)], {MON: done(), thursday: done()}, start=MON, stats_start=thursday)
    stats = summarize(h, MON, MON + timedelta(days=6), today=MON + timedelta(days=7))
    assert (stats.done, stats.failed) == (0, 0)


def test_week_cut_short_still_counts_when_the_target_is_met():
    thursday = MON + timedelta(days=3)
    logs = {thursday + timedelta(days=d): done() for d in range(2)}
    h = timeline([per_week(2)], logs, start=thursday)
    stats = summarize(h, MON, MON + timedelta(days=6), today=MON + timedelta(days=7))
    assert (stats.done, stats.failed) == (1, 0)


# --- Missed days, grace period and streak freezes ---------------------------------------------

MISS = DayLog(done_count=0, skipped=False, missed=True)


def test_missed_day_fails_right_away_even_today():
    h = timeline([daily()], {MON: MISS})
    assert day_status(h, MON, today=MON) is DayStatus.FAILED


def test_done_wins_over_a_missed_mark_and_missed_does_not_touch_other_days():
    h = timeline([daily()], {MON: DayLog(done_count=1, skipped=False, missed=True)})
    assert day_status(h, MON, today=MON + timedelta(days=1)) is DayStatus.DONE
    assert (
        day_status(h, MON + timedelta(days=1), today=MON + timedelta(days=1)) is DayStatus.PENDING
    )


def test_settled_date_waits_for_the_grace_period():
    tz = "Europe/Madrid"
    midnight = time(0, 0)
    morning = datetime(2026, 11, 10, 8, 0, tzinfo=UTC)  # 09:00 Madrid
    afternoon = datetime(2026, 11, 10, 12, 30, tzinfo=UTC)  # 13:30 Madrid
    assert logical_date(morning, tz, midnight) == date(2026, 11, 10)
    assert settled_date(morning, tz, midnight, 12) == date(2026, 11, 9)
    assert settled_date(afternoon, tz, midnight, 12) == date(2026, 11, 10)
    assert settled_date(morning, tz, midnight, 0) == date(2026, 11, 10)


def test_day_inside_the_grace_period_is_pending_and_keeps_the_streak():
    days = [MON + timedelta(days=i) for i in range(4)]
    h = timeline([daily()], {d: done() for d in days[:3]})
    today, settled = MON + timedelta(days=4), MON + timedelta(days=3)
    assert day_status(h, days[3], today, settled) is DayStatus.PENDING
    assert summarize(h, days[0], today, today, settled).current_streak == 3
    # Once the grace period is over, the same day fails and breaks the streak.
    assert day_status(h, days[3], today, today) is DayStatus.FAILED
    assert summarize(h, days[0], today, today, today).current_streak == 0


def test_grace_period_also_delays_failing_a_week():
    h = timeline([per_week(2)], {MON: done()})
    sunday, monday = MON + timedelta(days=6), MON + timedelta(days=7)
    assert summarize(h, MON, sunday, monday, MON).failed == 0
    assert summarize(h, MON, sunday, monday, monday).failed == 1


def run_of(h, n):
    return summarize(h, MON, MON + timedelta(days=n - 1), MON + timedelta(days=n))


def logs_from(pattern):
    """'x' done, '-' left empty, 's' skipped, 'm' missed; one character per day from Monday."""
    marks = {"x": done(), "s": SKIP, "m": MISS}
    return {MON + timedelta(days=i): marks[c] for i, c in enumerate(pattern) if c in marks}


def test_freeze_is_earned_every_n_days_and_covers_a_failure():
    h = timeline([daily()], logs_from("xxx-xx"), freeze=(3, 2))
    stats = run_of(h, 6)
    assert stats.current_streak == 5
    assert stats.best_streak == 5
    assert (stats.freezes, stats.freeze_max, stats.freeze_progress) == (0, 2, 2)
    # The covered day still counts as failed in the percentages.
    assert (stats.done, stats.failed) == (5, 1)


def test_a_failure_without_a_freeze_resets_streak_and_bank():
    h = timeline([daily()], logs_from("xx-xxx"), freeze=(3, 2))
    stats = run_of(h, 6)
    assert stats.current_streak == 3
    assert stats.best_streak == 3
    assert (stats.freezes, stats.freeze_progress) == (1, 0)


def test_bank_is_capped_and_reset_when_the_streak_breaks():
    h = timeline([daily()], logs_from("xxxxxx---"), freeze=(2, 2))
    stats = run_of(h, 9)
    # six done earn three freezes but only two fit; two failures spend them, the third breaks.
    assert stats.current_streak == 0
    assert stats.best_streak == 6
    assert stats.freezes == 0


def test_skipped_days_neither_earn_nor_spend_freezes():
    h = timeline([daily()], logs_from("xsx"), freeze=(2, 2))
    stats = run_of(h, 3)
    assert (stats.current_streak, stats.freezes, stats.freeze_progress) == (2, 1, 0)


def test_freezes_do_nothing_when_off():
    h = timeline([daily()], logs_from("xxx-xx"))
    stats = run_of(h, 6)
    assert (stats.current_streak, stats.best_streak, stats.freezes) == (2, 3, 0)


def test_freezes_cover_the_whole_history_whatever_the_schedule_versions():
    # A frequency change in the middle of the history does not hide the habit's freezes.
    later = daily(effective_from=MON + timedelta(days=3))
    h = timeline([daily(), later], logs_from("xxx-xx"), freeze=(3, 2))
    stats = run_of(h, 6)
    assert (stats.current_streak, stats.freezes) == (5, 0)


def test_turning_freezes_on_protects_days_already_lived():
    pattern = logs_from("xxxxxxx-xx")
    off = run_of(timeline([daily()], pattern), 10)
    on = run_of(timeline([daily()], pattern, freeze=(7, 3)), 10)
    assert off.current_streak == 2
    assert (on.current_streak, on.best_streak, on.freezes) == (9, 9, 0)


def test_frozen_days_show_in_the_calendar():
    h = timeline([daily()], logs_from("xxx-xx"), freeze=(3, 2))
    today = MON + timedelta(days=6)
    statuses = day_statuses(h, MON, MON + timedelta(days=5), today)
    assert statuses[MON + timedelta(days=3)] is DayStatus.FROZEN
    assert statuses[MON] is DayStatus.DONE
    assert frozen_days(h, today) == {MON + timedelta(days=3)}


def test_weekly_habits_earn_and_spend_freezes_per_week():
    sched = per_week(1)
    weeks = [MON + timedelta(weeks=i) for i in range(4)]
    h = timeline([sched], {weeks[0]: done(), weeks[1]: done(), weeks[3]: done()}, freeze=(2, 1))
    today = MON + timedelta(weeks=4, days=1)
    stats = summarize(h, MON, today, today)
    # Two weeks done earn a freeze, the empty third week spends it, the fourth is done again.
    assert (stats.current_streak, stats.best_streak, stats.freezes) == (3, 3, 0)
