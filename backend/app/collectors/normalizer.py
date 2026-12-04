"""Turn messy timetable text into structured values.

Handles Hungarian and English day names and abbreviations (H, K, SZE, CS, P, SZO, V),
time ranges like '18:00-19:30', '18.00–19.30', '18h - 19h30', '6pm-7:30pm', and
level / training type keywords in titles.
"""

import re
from datetime import time

from app.core.enums import AgeGroup, SkillLevel, TrainingType
from app.core.text import normalize_key, strip_accents

DAYS = {
    0: ["hetfo", "h", "monday", "mon", "mo"],
    1: ["kedd", "k", "tuesday", "tue", "tu"],
    2: ["szerda", "sze", "sz", "wednesday", "wed", "we"],
    3: ["csutortok", "cs", "csut", "thursday", "thu", "th"],
    4: ["pentek", "p", "pe", "pen", "friday", "fri", "fr"],
    5: ["szombat", "szo", "saturday", "sat", "sa"],
    6: ["vasarnap", "v", "vas", "sunday", "sun", "su"],
}
_DAY_LOOKUP = {name: wd for wd, names in DAYS.items() for name in names}

_TOK = r"(\d{1,2})(?:\s*[:.h]\s*(\d{2}))?\s*(am|pm|h)?"
_RANGE = re.compile(rf"\b{_TOK}\s*(?:-|–|—|to)\s*{_TOK}", re.I)


class NormalizationError(ValueError):
    pass


def parse_day(text: str) -> int:
    key = normalize_key(text)
    if key in _DAY_LOOKUP:
        return _DAY_LOOKUP[key]
    for name, wd in sorted(_DAY_LOOKUP.items(), key=lambda kv: -len(kv[0])):
        if len(name) >= 3 and key.startswith(name):
            return wd
    raise NormalizationError(f"Unknown day: {text!r}")


def _to_time(h: str, m: str | None, suffix: str | None) -> time:
    hour, minute = int(h), int(m or 0)
    suffix = (suffix or "").lower()
    if suffix == "pm" and hour < 12:
        hour += 12
    if suffix == "am" and hour == 12:
        hour = 0
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise NormalizationError(f"Invalid time {h}:{m}")
    return time(hour, minute)


def parse_time_range(text: str) -> tuple[time, time]:
    m = _RANGE.search(text)
    if not m:
        raise NormalizationError(f"No time range in {text!r}")
    h1, m1, s1, h2, m2, s2 = m.groups()
    end = _to_time(h2, m2, s2)
    start = _to_time(h1, m1, s1)
    if s1 is None and (s2 or "").lower() == "pm":
        pm_start = _to_time(h1, m1, "pm")  # '6-7:30pm' -> 18:00, but '11-12pm' stays 11:00
        if pm_start < end:
            start = pm_start
    return start, end


_LEVELS = [
    (SkillLevel.BEGINNER, ["kezdo", "beginner", "fundamentals", "alapok", "intro", "basics"]),
    (SkillLevel.INTERMEDIATE, ["kozephalado", "intermediate"]),
    (SkillLevel.COMPETITOR, ["versenyzo", "competition", "competitor", "fight team"]),
    (SkillLevel.ADVANCED, ["halado", "advanced"]),
    (SkillLevel.ALL, ["mindenszint", "minden szint", "all levels", "open"]),
]
_TYPES = [
    (TrainingType.OPEN_MAT, ["open mat", "openmat", "szabad edzes"]),
    (TrainingType.SPARRING, ["sparring", "kesztyus", "sparr"]),
    (TrainingType.CONDITIONING, ["eronleti", "conditioning", "strength", "hiit", "kondi"]),
    (TrainingType.TECHNIQUE, ["technika", "technique", "drill"]),
]
_AGES = [
    (AgeGroup.KIDS, ["gyerek", "kids", "children", "ovis"]),
    (AgeGroup.JUNIOR, ["junior", "ifjusagi", "teen", "diak"]),
]


def _match(text: str, table, default):
    low = strip_accents(text).lower()
    for value, words in table:
        if any(w in low for w in words):
            return value
    return default


def detect_level(text: str) -> SkillLevel:
    return _match(text, _LEVELS, SkillLevel.ALL)


def detect_training_type(text: str) -> TrainingType:
    return _match(text, _TYPES, TrainingType.MIXED)


def detect_age_group(text: str) -> AgeGroup:
    return _match(text, _AGES, AgeGroup.ADULT)


def resolve_sport(text: str, aliases: dict[str, str]) -> str | None:
    """`aliases` maps normalized alias -> sport slug (loaded once from sport_aliases).
    Longest alias found inside the text wins, so 'No-Gi BJJ' resolves to no-gi."""
    key = normalize_key(text)
    if key in aliases:
        return aliases[key]
    best = None
    for alias, slug in aliases.items():
        if len(alias) >= 3 and alias in key and (best is None or len(alias) > len(best[0])):
            best = (alias, slug)
    return best[1] if best else None


def strip_time_range(text: str) -> str:
    """'17:00-18:30 Kezdő Muay Thai' -> 'Kezdő Muay Thai'."""
    return _RANGE.sub("", text, count=1).strip(" -–—:|,") or text
