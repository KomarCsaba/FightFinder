"""Time helpers. All schedules are stored as local wall-clock times in the
location's IANA timezone (Europe/Budapest for now) so DST shifts never move
a 18:00 class to 17:00 or 19:00."""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

BUDAPEST = ZoneInfo("Europe/Budapest")


def now_local(tz: ZoneInfo = BUDAPEST) -> datetime:
    return datetime.now(tz)


def localize(d: date, t: time, tz: ZoneInfo = BUDAPEST) -> datetime:
    return datetime.combine(d, t, tzinfo=tz)


def daterange(start: date, end: date):
    """Inclusive date range."""
    cur = start
    while cur <= end:
        yield cur
        cur += timedelta(days=1)


def minutes(t: time) -> int:
    return t.hour * 60 + t.minute


def parse_hhmm(value: str) -> time:
    h, m = value.replace(".", ":").split(":")
    return time(int(h), int(m))
