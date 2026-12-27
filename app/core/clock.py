from datetime import UTC, date, datetime, timedelta, timezone

# India has one time zone and no daylight saving, so a fixed offset is exact.
INDIA = timezone(timedelta(hours=5, minutes=30))


def utc_now() -> datetime:
    return datetime.now(UTC)


def today_in_india() -> date:
    return datetime.now(INDIA).date()


def years_between(start: date, end: date) -> int:
    has_had_anniversary = (end.month, end.day) >= (start.month, start.day)
    return end.year - start.year - (0 if has_had_anniversary else 1)
