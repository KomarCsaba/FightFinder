"""Timetables as running text: PDF text layers, OCR output, plain text pages.

HÉTFŐ                         Hétfő 18:00-19:30 Muay Thai kezdő
18:00-19:30 Muay Thai         K: 19.00–20.30 BJJ (gi)
19:30-21:00 BJJ haladó
"""

import re

from app.collectors.base import RawClass
from app.collectors.normalizer import NormalizationError, parse_day, parse_time_range

_DAY_PREFIX = re.compile(r"^\s*([A-Za-zÀ-ž]{1,12})\.?\s*[:\-–]?\s*(.*)$")


def _day_prefix(line: str) -> tuple[str | None, str]:
    m = _DAY_PREFIX.match(line)
    if not m:
        return None, line
    word, rest = m.group(1), m.group(2)
    try:
        parse_day(word)
    except NormalizationError:
        return None, line
    # single letters (H, K, P, V) only count when a time follows, to avoid false hits
    if len(word) <= 2 and not re.match(r"\d", rest):
        return None, line
    return word, rest


def parse_text(text: str) -> list[RawClass]:
    out: list[RawClass] = []
    day: str | None = None
    for raw_line in text.splitlines():
        line = re.sub(r"\s+", " ", raw_line).strip(" |•·-*")
        if not line:
            continue
        word, rest = _day_prefix(line)
        if word:
            day = word
            line = rest
            if not line:
                continue
        if day is None:
            continue
        try:
            parse_time_range(line)
        except NormalizationError:
            continue
        out.append(RawClass(day=day, time_range=line, title=line, sport_hint=line))
    return out
