"""Sun Prairie Utilities Rg-2 time-of-day rules (no Home Assistant imports)."""

from datetime import date, datetime, timedelta

FIXED_HOLIDAYS = {(1, 1), (7, 4), (12, 25)}


def is_holiday(day: date) -> bool:
    """Return whether the day is one of the six off-peak holidays."""
    if (day.month, day.day) in FIXED_HOLIDAYS:
        return True
    weekday = day.weekday()
    before = day - timedelta(days=1)
    if weekday == 0 and (before.month, before.day) in FIXED_HOLIDAYS:
        return True
    return (
        (day.month == 5 and weekday == 0 and day.day >= 25)
        or (day.month == 9 and weekday == 0 and day.day <= 7)
        or (day.month == 11 and weekday == 3 and 22 <= day.day <= 28)
    )


def is_on_peak(local: datetime) -> bool:
    """Return whether the hour that starts at this local time is on-peak."""
    return local.weekday() < 5 and 8 <= local.hour < 20 and not is_holiday(local.date())
