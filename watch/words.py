"""Times and sizes as people in the office say them. Everything else here counts in UTC, where no
hour comes twice in October."""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

FIRM_TIME = ZoneInfo("Europe/Kyiv")


def day(time: datetime) -> date:
    return time.astimezone(FIRM_TIME).date()


def clock(time: datetime, now: datetime) -> str:
    """With the date, when it was not today."""
    here = time.astimezone(FIRM_TIME)
    return f"{here:%H:%M}" if day(time) == day(now) else f"{here:%d.%m, %H:%M}"


def duration(time: timedelta) -> str:
    minutes = max(1, round(time.total_seconds() / 60))
    if minutes < 60:
        return f"{minutes} хв"
    hours, minutes = divmod(minutes, 60)
    if hours < 48:
        return f"{hours} год {minutes} хв" if minutes else f"{hours} год"
    return f"{hours // 24} дн."


def size(number: float) -> str:
    """In thousands, as disks are sold."""
    units = ["Б", "КБ", "МБ", "ГБ", "ТБ"]
    while number >= 1000 and len(units) > 1:
        number /= 1000
        units.pop(0)
    digits = 0 if number >= 10 or units[0] == "Б" else 1
    return f"{number:.{digits}f} {units[0]}".replace(".", ",")
