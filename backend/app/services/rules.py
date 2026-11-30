"""Pure habit calculation rules: what is due, what failed, percentages and streaks.

No database or clock access here, so every rule is testable with fixed dates.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from enum import StrEnum
from typing import Literal
from zoneinfo import ZoneInfo

ScheduleType = Literal["daily", "weekdays", "times_per_period"]
PeriodUnit = Literal["week", "month"]
HabitKind = Literal["build", "limit"]


class DayStatus(StrEnum):
    DONE = "done"
    FAILED = "failed"
    SKIPPED = "skipped"
    PENDING = "pending"
    SLIPPED = "slipped"
    FROZEN = "frozen"
    NOT_DUE = "not_due"


@dataclass(frozen=True)
class Schedule:
    effective_from: date
    type: ScheduleType
    times_per_day: int = 1
    weekdays: frozenset[int] = frozenset()
    period_unit: PeriodUnit | None = None
    period_target: int | None = None
    freeze_every: int = 0
    freeze_max: int = 0


@dataclass(frozen=True)
class DayLog:
    done_count: int
    skipped: bool
    missed: bool = False


@dataclass(frozen=True)
class HabitTimeline:
    start_date: date
    end_date: date | None
    stats_start_date: date | None
    schedules: tuple[Schedule, ...]
    logs: Mapping[date, DayLog] = field(default_factory=dict)
    kind: HabitKind = "build"


@dataclass(frozen=True)
class TodayEntry:
    due: bool
    status: DayStatus
    done_count: int
    times_per_day: int
    period_done: int | None = None
    period_target: int | None = None


@dataclass(frozen=True)
class Unit:
    """One countable unit for statistics: a due day, or a period for times_per_period."""

    first_day: date
    last_day: date
    outcome: DayStatus
    freeze_every: int = 0
    freeze_max: int = 0


@dataclass(frozen=True)
class Stats:
    done: int
    failed: int
    skipped: int
    percentage: float | None
    current_streak: int
    best_streak: int
    freezes: int = 0
    freeze_max: int = 0
    freeze_progress: int = 0


@dataclass(frozen=True)
class Streaks:
    current: int
    best: int
    freezes: int
    progress: int
    frozen: frozenset[date]


def logical_date(now: datetime, timezone_name: str, day_cutoff: time) -> date:
    local = now.astimezone(ZoneInfo(timezone_name))
    if local.time() < day_cutoff:
        return local.date() - timedelta(days=1)
    return local.date()


def settled_date(now: datetime, timezone_name: str, day_cutoff: time, grace_hours: int = 0) -> date:
    """The first day that is not closed yet: a day only counts as failed `grace_hours` after it ends."""
    return logical_date(now - timedelta(hours=grace_hours), timezone_name, day_cutoff)


def schedule_on(schedules: tuple[Schedule, ...], day: date) -> Schedule | None:
    current = None
    for schedule in sorted(schedules, key=lambda s: s.effective_from):
        if schedule.effective_from <= day:
            current = schedule
    return current


def period_bounds(unit: PeriodUnit, day: date) -> tuple[date, date]:
    if unit == "week":
        start = day - timedelta(days=day.weekday())
        return start, start + timedelta(days=6)
    start = day.replace(day=1)
    next_month = (start + timedelta(days=32)).replace(day=1)
    return start, next_month - timedelta(days=1)


def _in_range(habit: HabitTimeline, day: date) -> bool:
    return habit.start_date <= day and (habit.end_date is None or day <= habit.end_date)


def _log(habit: HabitTimeline, day: date) -> DayLog:
    return habit.logs.get(day, DayLog(done_count=0, skipped=False))


def _is_done(habit: HabitTimeline, day: date, schedule: Schedule) -> bool:
    return _log(habit, day).done_count >= schedule.times_per_day


def _scheduled_weekday(schedule: Schedule, day: date) -> bool:
    return schedule.type == "daily" or day.weekday() in schedule.weekdays


def _period_days(habit: HabitTimeline, schedule: Schedule, day: date) -> tuple[date, date]:
    """Days of the period around `day` that share its schedule version and the habit's range."""
    assert schedule.period_unit is not None
    start, end = period_bounds(schedule.period_unit, day)
    start = max(start, schedule.effective_from, habit.start_date)
    later = [
        s.effective_from for s in habit.schedules if s.effective_from > schedule.effective_from
    ]
    if later:
        end = min(end, min(later) - timedelta(days=1))
    if habit.end_date is not None:
        end = min(end, habit.end_date)
    return start, end


def _days(first: date, last: date):
    day = first
    while day <= last:
        yield day
        day += timedelta(days=1)


def _period_done(
    habit: HabitTimeline, schedule: Schedule, day: date, exclude: date | None = None
) -> int:
    start, end = _period_days(habit, schedule, day)
    return sum(1 for d in _days(start, end) if d != exclude and _is_done(habit, d, schedule))


def _days_done(habit: HabitTimeline, first: date, last: date, schedule: Schedule) -> int:
    return sum(1 for d in _days(first, last) if _is_done(habit, d, schedule))


def _limit_day_status(
    habit: HabitTimeline, day: date, settled: date, schedule: Schedule
) -> DayStatus:
    """A limit habit's day: doing it is a slip, a failure once it goes over the allowance."""
    if schedule.type != "times_per_period" and not _scheduled_weekday(schedule, day):
        return DayStatus.NOT_DUE
    if not _is_done(habit, day, schedule):
        return DayStatus.DONE if day < settled else DayStatus.PENDING
    if schedule.type != "times_per_period":
        return DayStatus.FAILED
    assert schedule.period_target is not None
    start, _ = _period_days(habit, schedule, day)
    over = _days_done(habit, start, day, schedule) > schedule.period_target
    return DayStatus.FAILED if over else DayStatus.SLIPPED


def day_status(
    habit: HabitTimeline, day: date, today: date, settled: date | None = None
) -> DayStatus:
    """`settled` is the first day not closed yet (see `settled_date`); it defaults to `today`."""
    settled = settled or today
    schedule = schedule_on(habit.schedules, day)
    if schedule is None or not _in_range(habit, day):
        return DayStatus.NOT_DUE
    log = _log(habit, day)
    if log.skipped:
        return DayStatus.SKIPPED
    if habit.kind == "limit":
        return _limit_day_status(habit, day, settled, schedule)
    if _is_done(habit, day, schedule):
        return DayStatus.DONE
    if schedule.type == "times_per_period":
        assert schedule.period_target is not None
        if day < settled or _period_done(habit, schedule, day) >= schedule.period_target:
            return DayStatus.NOT_DUE
        return DayStatus.PENDING
    if not _scheduled_weekday(schedule, day):
        return DayStatus.NOT_DUE
    return DayStatus.FAILED if log.missed or day < settled else DayStatus.PENDING


def today_entry(habit: HabitTimeline, today: date, settled: date | None = None) -> TodayEntry:
    schedule = schedule_on(habit.schedules, today)
    log = _log(habit, today)
    if schedule is None or not _in_range(habit, today):
        return TodayEntry(False, DayStatus.NOT_DUE, log.done_count, 1)
    status = day_status(habit, today, today, settled)
    if schedule.type == "times_per_period":
        assert schedule.period_target is not None
        if habit.kind == "limit":
            return TodayEntry(
                due=True,
                status=status,
                done_count=log.done_count,
                times_per_day=schedule.times_per_day,
                period_done=_period_done(habit, schedule, today),
                period_target=schedule.period_target,
            )
        due = _period_done(habit, schedule, today, exclude=today) < schedule.period_target
        return TodayEntry(
            due=due,
            status=status if due else DayStatus.NOT_DUE,
            done_count=log.done_count,
            times_per_day=schedule.times_per_day,
            period_done=_period_done(habit, schedule, today),
            period_target=schedule.period_target,
        )
    return TodayEntry(
        due=_scheduled_weekday(schedule, today),
        status=status,
        done_count=log.done_count,
        times_per_day=schedule.times_per_day,
    )


def _units(
    habit: HabitTimeline, last: date, today: date, settled: date | None = None
) -> list[Unit]:
    """Every countable unit from the start of the habit (or of its stats) up to `last`."""
    settled = settled or today
    first = max(habit.start_date, habit.stats_start_date or habit.start_date)
    if habit.end_date is not None:
        last = min(last, habit.end_date)
    units: list[Unit] = []
    seen_periods: set[tuple[date, date]] = set()
    for day in _days(first, last):
        schedule = schedule_on(habit.schedules, day)
        if schedule is None:
            continue
        if schedule.type != "times_per_period":
            if _scheduled_weekday(schedule, day):
                outcome = day_status(habit, day, today, settled)
                units.append(Unit(day, day, outcome, schedule.freeze_every, schedule.freeze_max))
            continue
        assert schedule.period_target is not None and schedule.period_unit is not None
        period = _period_days(habit, schedule, day)
        if period in seen_periods:
            continue
        seen_periods.add(period)
        counted_from = max(period[0], first)
        counted = _days_done(habit, counted_from, period[1], schedule)
        full = period_bounds(schedule.period_unit, day)
        cut_short = (counted_from, period[1]) != full
        if habit.kind == "limit":
            outcome = _limit_period_outcome(counted, schedule.period_target, period[1], settled)
        elif counted >= schedule.period_target:
            outcome = DayStatus.DONE
        elif period[1] < settled:
            # A period cut short by the habit's start or end, the stats start or a schedule
            # change had fewer days to reach the target, so missing it is not held against you.
            outcome = DayStatus.NOT_DUE if cut_short else DayStatus.FAILED
        else:
            outcome = DayStatus.PENDING
        units.append(
            Unit(period[0], period[1], outcome, schedule.freeze_every, schedule.freeze_max)
        )
    return units


def _limit_period_outcome(slips: int, allowance: int, last_day: date, settled: date) -> DayStatus:
    if slips > allowance:
        return DayStatus.FAILED
    return DayStatus.DONE if last_day < settled else DayStatus.PENDING


def _streaks(units: list[Unit], today: date) -> Streaks:
    """Replays the units in order.

    Every `freeze_every` units done in a row earn one freeze, up to `freeze_max`. A failure spends a
    freeze when one is banked, so the streak holds (the unit stays failed in the percentages);
    without one the streak and the bank reset. Skipped, pending and not-due units change nothing.
    """
    current = best = progress = freezes = 0
    frozen: set[date] = set()
    for unit in units:
        if unit.first_day > today:
            continue
        freezes = min(freezes, unit.freeze_max)
        if unit.outcome is DayStatus.DONE:
            current += 1
            best = max(best, current)
            progress += 1
            if unit.freeze_every and progress >= unit.freeze_every:
                freezes = min(freezes + 1, unit.freeze_max)
                progress = 0
        elif unit.outcome is DayStatus.FAILED:
            progress = 0
            if freezes:
                freezes -= 1
                frozen.add(unit.first_day)
            else:
                current = 0
    return Streaks(current, best, freezes, progress, frozenset(frozen))


def frozen_days(habit: HabitTimeline, today: date, settled: date | None = None) -> frozenset[date]:
    """First days of the failed units that a freeze covered."""
    return _streaks(_units(habit, today, today, settled), today).frozen


def day_statuses(
    habit: HabitTimeline, first: date, last: date, today: date, settled: date | None = None
) -> dict[date, DayStatus]:
    """Status of every day in [first, last], with freeze-covered failures shown as frozen."""
    frozen = frozen_days(habit, today, settled)
    result = {}
    for day in _days(first, last):
        status = day_status(habit, day, today, settled)
        result[day] = DayStatus.FROZEN if status is DayStatus.FAILED and day in frozen else status
    return result


def summarize(
    habit: HabitTimeline, first: date, last: date, today: date, settled: date | None = None
) -> Stats:
    """Stats over [first, last]; a period belongs to the range that holds its last day."""
    all_units = _units(habit, max(last, today) + timedelta(days=31), today, settled)
    in_range = [u for u in all_units if first <= u.last_day <= last]
    done = sum(1 for u in in_range if u.outcome is DayStatus.DONE)
    failed = sum(1 for u in in_range if u.outcome is DayStatus.FAILED)
    skipped = sum(1 for u in in_range if u.outcome is DayStatus.SKIPPED)
    percentage = round(100 * done / (done + failed), 1) if done + failed else None
    streaks = _streaks(all_units, today)
    schedule = schedule_on(habit.schedules, today)
    return Stats(
        done,
        failed,
        skipped,
        percentage,
        streaks.current,
        streaks.best,
        streaks.freezes,
        schedule.freeze_max if schedule else 0,
        streaks.progress,
    )
