"""Forstår datoer og uger, som man skriver dem på dansk."""

import datetime
import re
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Copenhagen")

WEEKDAYS = ["mandag", "tirsdag", "onsdag", "torsdag", "fredag", "lørdag", "søndag"]


class DateError(ValueError):
    pass


def today() -> datetime.date:
    return datetime.datetime.now(TZ).date()


def _norm(text: str) -> str:
    text = text.strip().lower()
    for a, b in (("ø", "oe"), ("æ", "ae"), ("å", "aa")):
        text = text.replace(a, b)
    return re.sub(r"\s+", " ", text)


_WEEKDAYS_NORM = [_norm(d) for d in WEEKDAYS]


def parse_day(text: str | None, *, base: datetime.date | None = None) -> datetime.date:
    """'i dag', 'i morgen', 'fredag', '2026-12-18', '18-12-2026', '18/12' ..."""
    base = base or today()
    if text is None or not text.strip():
        return base
    t = _norm(text)
    if t in {"i dag", "idag", "today", "nu"}:
        return base
    if t in {"i morgen", "imorgen", "tomorrow"}:
        return base + datetime.timedelta(days=1)
    if t in {"i overmorgen", "overmorgen"}:
        return base + datetime.timedelta(days=2)
    if t in {"i gaar", "igaar", "yesterday"}:
        return base - datetime.timedelta(days=1)
    t = t.removeprefix("paa ").removeprefix("naeste ")
    if t in _WEEKDAYS_NORM:
        delta = (_WEEKDAYS_NORM.index(t) - base.weekday()) % 7
        return base + datetime.timedelta(days=delta)
    try:
        return datetime.date.fromisoformat(t)
    except ValueError:
        pass
    m = re.fullmatch(r"(\d{1,2})[./-](\d{1,2})(?:[./-](\d{2,4}))?", t)
    if m:
        day, month = int(m.group(1)), int(m.group(2))
        year = int(m.group(3)) if m.group(3) else base.year
        if year < 100:
            year += 2000
        try:
            return datetime.date(year, month, day)
        except ValueError as e:
            raise DateError(f"'{text}' er ikke en gyldig dato.") from e
    raise DateError(
        f"Kunne ikke forstå datoen '{text}'. Brug fx 'i dag', 'i morgen', 'fredag' eller '2026-12-18'."
    )


def iso_week(day: datetime.date) -> str:
    iso = day.isocalendar()
    return f"{iso[0]}-W{iso[1]}"


def parse_week(text: str | None, *, base: datetime.date | None = None) -> str:
    """'denne uge', 'næste uge', 'uge 51', '2026-W51' eller en dato i ugen."""
    base = base or today()
    if text is None or not text.strip():
        return iso_week(base)
    t = _norm(text)
    if t in {"denne", "denne uge", "nu", "this week", "current"}:
        return iso_week(base)
    if t in {"naeste", "naeste uge", "next", "next week"}:
        return iso_week(base + datetime.timedelta(days=7))
    if t in {"forrige", "forrige uge", "sidste uge", "last week"}:
        return iso_week(base - datetime.timedelta(days=7))
    m = re.fullmatch(r"(\d{4})-?w(\d{1,2})", t)
    if m:
        return _checked_week(int(m.group(1)), int(m.group(2)), text)
    m = re.fullmatch(r"(?:uge )?(\d{1,2})", t)
    if m:
        week = int(m.group(1))
        year = base.isocalendar()[0]
        # "uge 2" sagt i december betyder næste års uge 2.
        if week < base.isocalendar()[1] - 26:
            year += 1
        return _checked_week(year, week, text)
    return iso_week(parse_day(text, base=base))


def _checked_week(year: int, week: int, text: str) -> str:
    try:
        datetime.date.fromisocalendar(year, week, 1)
    except ValueError as e:
        raise DateError(f"'{text}' er ikke en gyldig uge.") from e
    return f"{year}-W{week}"


def day_start(day: datetime.date) -> datetime.datetime:
    return datetime.datetime(day.year, day.month, day.day, tzinfo=TZ)


def describe_day(day: datetime.date, *, base: datetime.date | None = None) -> str:
    base = base or today()
    rel = {0: "i dag", 1: "i morgen", -1: "i går"}.get((day - base).days)
    name = WEEKDAYS[day.weekday()]
    label = f"{name} {day.day}/{day.month} {day.year}"
    return f"{rel}, {label}" if rel else label
