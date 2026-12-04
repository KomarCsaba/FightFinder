"""Layout parsers on plain rows of strings, shared by HTML, PDF, spreadsheet and CSV.

grid:     a header row with day names; each cell lists '18:00-19:30 Muay Thai' entries
records:  one class per row; columns found by header names (day, time or start/end,
          class, coach, level, location) or given as indexes
"""

import re
from collections.abc import Sequence

from app.collectors.base import RawClass
from app.collectors.normalizer import NormalizationError, parse_day, parse_time_range
from app.core.text import normalize_key

Rows = Sequence[Sequence[str | None]]

HEADER_ALIASES = {
    "day": ["nap", "day", "napok", "weekday"],
    "time": ["idopont", "ido", "time", "ora", "idosav", "hours"],
    "start": ["kezdes", "start", "from", "tol", "kezdete"],
    "end": ["vege", "end", "to", "ig", "befejezes"],
    "title": [
        "edzes",
        "oraneve",
        "orak",
        "class",
        "training",
        "program",
        "megnevezes",
        "sportag",
        "sport",
        "tevekenyseg",
        "foglalkozas",
    ],
    "coach": ["edzo", "coach", "trainer", "instructor", "oktato", "mester"],
    "level": ["szint", "level", "csoport", "group"],
    "location": ["helyszin", "terem", "location", "room", "venue"],
}


def _cell(v) -> str:
    if v is None:
        return ""
    return re.sub(r"\s+", " ", str(v)).strip()


def split_entries(cell: str) -> list[str]:
    """One cell may hold several classes: split before each time range."""
    parts = re.split(r"\n+|(?=\b\d{1,2}[:.]\d{2}\s*[-–—])", cell)
    return [p.strip(" ,;|") for p in parts if p and p.strip(" ,;|")]


def _is_day(text: str) -> bool:
    try:
        parse_day(text)
        return True
    except NormalizationError:
        return False


def parse_grid_rows(rows: Rows) -> list[RawClass]:
    """Finds the first row with ≥2 day names and reads the columns below it."""
    out: list[RawClass] = []
    header_idx, day_cols = None, {}
    for i, row in enumerate(rows):
        cols = {j: _cell(c) for j, c in enumerate(row) if _cell(c) and _is_day(_cell(c))}
        if len(cols) >= 2:
            header_idx, day_cols = i, cols
            break
    if header_idx is None:
        return out
    for row in rows[header_idx + 1 :]:
        row_label = _cell(row[0]) if row else ""
        for j, day in day_cols.items():
            if j >= len(row) or row[j] is None:
                continue
            raw = str(row[j])
            for entry in split_entries(raw):
                text = entry
                try:
                    parse_time_range(text)
                except NormalizationError:
                    # time may be in the first column of the row ('18:00-19:30' | 'BJJ')
                    if not row_label:
                        continue
                    text = f"{row_label} {entry}"
                    try:
                        parse_time_range(text)
                    except NormalizationError:
                        continue
                out.append(RawClass(day=day, time_range=text, title=text, sport_hint=text))
    return out


def find_columns(header: Sequence[str | None]) -> dict[str, int]:
    """Exact header names win over prefixes ('Óra neve' is the class, not the time).
    Keys are normalized without spaces or accents ('Óra neve' -> 'oraneve')."""
    found: dict[str, int] = {}
    keys = [normalize_key(_cell(h)) for h in header]
    for exact in (True, False):
        for j, key in enumerate(keys):
            if not key or j in found.values():
                continue
            for field, aliases in HEADER_ALIASES.items():
                if field in found:
                    continue
                if any(key == a if exact else (len(a) >= 3 and key.startswith(a)) for a in aliases):
                    found[field] = j
                    break
    return found


def parse_record_rows(rows: Rows, columns: dict[str, int] | None = None) -> list[RawClass]:
    """Each row is a class. Without `columns`, the header row is detected by names.
    Blank day cells inherit the previous row's day (merged cells / rowspans)."""
    start = 0
    if columns is None:
        for i, row in enumerate(rows[:10]):
            cols = find_columns(row)
            if "day" in cols and ("time" in cols or "start" in cols) and "title" in cols:
                columns, start = cols, i + 1
                break
        else:
            return []
    out: list[RawClass] = []
    current_day = ""

    def get(row, field) -> str:
        j = columns.get(field)
        return _cell(row[j]) if j is not None and j < len(row) else ""

    for row in rows[start:]:
        day = get(row, "day") or current_day
        if not day or not _is_day(day):
            continue
        current_day = day
        time_text = get(row, "time") or f"{get(row, 'start')}-{get(row, 'end')}"
        title = get(row, "title")
        if not title:
            continue
        out.append(
            RawClass(
                day=day,
                time_range=time_text,
                title=title,
                sport_hint=title,
                level_hint=get(row, "level") or None,
                coach=get(row, "coach") or None,
                location_hint=get(row, "location") or None,
            )
        )
    return out


def parse_any_rows(rows: Rows) -> list[RawClass]:
    """Try record layout first (explicit columns), then grid."""
    return parse_record_rows(rows) or parse_grid_rows(rows)
