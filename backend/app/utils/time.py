from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo


def day_bounds(day: date, tz: str) -> tuple[datetime, datetime]:
    local = ZoneInfo(tz)
    start = datetime.combine(day, time.min, tzinfo=local)
    end = start + timedelta(days=1)
    return start.astimezone(UTC), end.astimezone(UTC)


def month_bounds(year: int, month: int, tz: str) -> tuple[datetime, datetime]:
    local = ZoneInfo(tz)
    start = datetime(year, month, 1, tzinfo=local)
    if month == 12:
        end = datetime(year + 1, 1, 1, tzinfo=local)
    else:
        end = datetime(year, month + 1, 1, tzinfo=local)
    return start.astimezone(UTC), end.astimezone(UTC)


def local_date(value: datetime, tz: str) -> date:
    return value.astimezone(ZoneInfo(tz)).date()


def local_time_label(value: datetime, tz: str) -> str:
    return value.astimezone(ZoneInfo(tz)).strftime("%H:%M")
