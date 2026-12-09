from datetime import date, datetime, time
from typing import Literal, Self
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator

from app.services.rules import DayStatus, HabitKind

Weekday = int
Weekdays = list[Weekday] | None


def _check_weekdays(days: Weekdays) -> Weekdays:
    if days is None:
        return None
    if not days or any(d < 0 or d > 6 for d in days):
        raise ValueError("weekdays must be a non-empty list of 0 (Monday) to 6 (Sunday)")
    return sorted(set(days))


FREEZE_EVERY = (
    "Streak freezes: one is earned every this many days (or weeks or months, for "
    "times_per_period) done in a row. A setting of the habit that covers its whole history. "
    "0 turns freezes off"
)
FREEZE_MAX = "Most freezes that can be banked; 0 turns freezes off"


class ScheduleIn(BaseModel):
    type: Literal["daily", "weekdays", "times_per_period"]
    times_per_day: int = Field(1, ge=1, le=50)
    weekdays: Weekdays = Field(
        None, description="0 = Monday … 6 = Sunday; only for type 'weekdays'"
    )
    period_unit: Literal["week", "month"] | None = None
    period_target: int | None = Field(None, ge=1, le=31)

    _weekdays = field_validator("weekdays")(_check_weekdays)

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.type == "weekdays" and not self.weekdays:
            raise ValueError("type 'weekdays' needs weekdays")
        if self.type != "weekdays" and self.weekdays:
            raise ValueError("weekdays only apply to type 'weekdays'")
        is_period = self.type == "times_per_period"
        if is_period != (self.period_unit is not None and self.period_target is not None):
            raise ValueError(
                "period_unit and period_target are required for, and only for, 'times_per_period'"
            )
        if self.period_unit == "week" and self.period_target and self.period_target > 7:
            raise ValueError("a week holds at most 7 days")
        return self


class ScheduleCreate(ScheduleIn):
    effective_from: date


class ScheduleOut(ScheduleIn):
    effective_from: date


class HabitCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    kind: HabitKind = Field(
        "build",
        description="'build': success is doing it. 'limit': success is not doing it; "
        "times_per_period then means at most period_target days per period",
    )
    color: str | None = Field(None, max_length=16)
    icon: str | None = Field(None, max_length=64)
    priority: int = Field(
        0, ge=0, le=3, description="Flag: 0 none, 1 low (blue), 2 medium (yellow), 3 high (red)"
    )
    start_date: date | None = Field(None, description="Defaults to the user's today")
    end_date: date | None = None
    stats_start_date: date | None = None
    sort_order: int = 0
    freeze_every: int = Field(0, ge=0, le=366, description=FREEZE_EVERY)
    freeze_max: int = Field(0, ge=0, le=10, description=FREEZE_MAX)
    schedule: ScheduleIn

    @model_validator(mode="after")
    def _limit_counts_days(self) -> Self:
        if self.kind == "limit" and self.schedule.times_per_day != 1:
            raise ValueError("limit habits count days, so times_per_day must be 1")
        if self.kind == "limit" and self.freeze_max:
            raise ValueError("limit habits have no streak freezes")
        if (self.freeze_every > 0) != (self.freeze_max > 0):
            raise ValueError("freeze_every and freeze_max must both be set, or both be 0")
        return self


class HabitUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=120)
    color: str | None = Field(None, max_length=16)
    icon: str | None = Field(None, max_length=64)
    priority: int | None = Field(None, ge=0, le=3)
    start_date: date | None = None
    end_date: date | None = None
    stats_start_date: date | None = None
    sort_order: int | None = None
    archived: bool | None = None
    freeze_every: int | None = Field(None, ge=0, le=366, description=FREEZE_EVERY)
    freeze_max: int | None = Field(None, ge=0, le=10, description=FREEZE_MAX)

    @model_validator(mode="after")
    def _freezes_together(self) -> Self:
        every, most = self.freeze_every, self.freeze_max
        if (every is None) != (most is None):
            raise ValueError("send freeze_every and freeze_max together")
        if every is not None and (every > 0) != (most > 0):
            raise ValueError("freeze_every and freeze_max must both be set, or both be 0")
        return self


class HabitOut(BaseModel):
    id: int
    name: str
    kind: HabitKind
    color: str | None
    icon: str | None
    priority: int
    start_date: date
    end_date: date | None
    stats_start_date: date | None
    archived: bool
    sort_order: int
    freeze_every: int
    freeze_max: int
    schedule: ScheduleOut
    schedules: list[ScheduleOut]


class LogPut(BaseModel):
    done_count: int = Field(0, ge=0, le=100)
    skipped: bool = Field(False, description="Excused day: counts neither for nor against")
    missed: bool = Field(
        False,
        description="'I did not do it': the day fails now, without waiting for the grace period",
    )
    note: str | None = Field(None, max_length=2000)

    @model_validator(mode="after")
    def _one_mark(self) -> Self:
        if self.skipped and self.missed:
            raise ValueError("a day cannot be both skipped and missed")
        if self.missed and self.done_count:
            raise ValueError("a missed day cannot have completions")
        return self


class LogDone(BaseModel):
    count: int = Field(1, ge=1, le=100)


class LogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    habit_id: int
    date: date
    done_count: int
    skipped: bool
    missed: bool
    note: str | None
    source: str | None
    updated_at: datetime


class ReminderIn(BaseModel):
    time_local: time
    weekdays: Weekdays = None
    enabled: bool = True

    _weekdays = field_validator("weekdays")(_check_weekdays)


class ReminderUpdate(BaseModel):
    time_local: time | None = None
    weekdays: Weekdays = None
    enabled: bool | None = None

    _weekdays = field_validator("weekdays")(_check_weekdays)


class ReminderOut(BaseModel):
    id: int
    habit_id: int
    time_local: time
    weekdays: Weekdays
    enabled: bool


class PushDeviceIn(BaseModel):
    token: str = Field(pattern=r"^Expo(nent)?PushToken\[[^\]\s]+\]$", max_length=255)
    platform: Literal["android", "ios"] | None = None


class WebhookIn(BaseModel):
    url: HttpUrl


class WebhookOut(BaseModel):
    id: int
    url: str
    created_at: datetime


class LoginIn(BaseModel):
    email: str
    password: str


class DeviceLoginIn(LoginIn):
    device_name: str = Field("mobile", min_length=1, max_length=64)


class TokenCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    scope: Literal["read", "write"]


class TokenOut(BaseModel):
    id: int
    name: str
    scope: Literal["read", "write", "device"]
    created_at: datetime
    last_used: datetime | None
    revoked_at: datetime | None = None
    current: bool = False


class TokenCreated(TokenOut):
    token: str = Field(description="Shown only once")


class MeOut(BaseModel):
    id: int
    email: str
    display_name: str
    timezone: str
    day_cutoff: time
    grace_hours: int
    role: str


class MeUpdate(BaseModel):
    display_name: str | None = Field(None, min_length=1, max_length=120)
    timezone: str | None = None
    day_cutoff: time | None = None
    grace_hours: int | None = Field(
        None, ge=0, le=48, description="Hours after a day ends before it can fail"
    )

    @field_validator("timezone")
    @classmethod
    def _known_timezone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as error:
            raise ValueError(f"unknown timezone {value!r}") from error
        return value


class TodayItem(BaseModel):
    habit_id: int
    name: str
    kind: HabitKind
    color: str | None
    icon: str | None
    priority: int
    status: DayStatus
    done_count: int
    times_per_day: int
    period_done: int | None
    period_target: int | None


class TodayOut(BaseModel):
    date: date
    items: list[TodayItem]


class HabitMonth(BaseModel):
    habit_id: int
    name: str
    percentage: float | None
    days: dict[date, DayStatus]


class MonthOut(BaseModel):
    month: str
    habits: list[HabitMonth]


class MonthPercentage(BaseModel):
    month: str
    percentage: float | None


class HabitYear(BaseModel):
    habit_id: int
    name: str
    percentage: float | None
    months: list[MonthPercentage]
    days: dict[date, DayStatus]


class YearOut(BaseModel):
    year: int
    habits: list[HabitYear]


class HabitStatsOut(BaseModel):
    habit_id: int
    from_date: date
    to_date: date
    done: int
    failed: int
    skipped: int
    percentage: float | None
    current_streak: int
    best_streak: int
    freezes: int = Field(description="Streak freezes banked now")
    freeze_max: int
    freeze_progress: int = Field(description="Units done in a row towards the next freeze")


class AwtrixHabit(BaseModel):
    id: int
    name: str
    icon: str | None
    color: str | None


class AwtrixStreak(BaseModel):
    name: str
    streak: int


class AwtrixOut(BaseModel):
    date: date
    pending: int
    done: int
    total: int
    pending_habits: list[AwtrixHabit]
    done_habits: list[AwtrixHabit]
    top_streaks: list[AwtrixStreak]


class ErrorOut(BaseModel):
    code: str
    message: str
