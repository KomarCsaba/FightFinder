"""Generic HTML timetable parsers (BeautifulSoup).

Two layouts cover most gym websites:
  * grid:  header row = days, each cell lists '18:00-19:30 Muay Thai' entries
  * rows:  one row per class with day | time | class [| coach] columns
Adapters pick a layout and a CSS selector; site-specific quirks stay in the adapter.
"""

from bs4 import BeautifulSoup, Tag

from app.collectors.base import RawClass
from app.collectors.normalizer import NormalizationError, parse_day, parse_time_range


def _cells(row: Tag) -> list[Tag]:
    return row.find_all(["td", "th"], recursive=False)


def _entries(cell: Tag) -> list[str]:
    """Split a cell into one string per class (by <li>, <p>, <div> or <br>)."""
    blocks = cell.find_all(["li", "p", "div"])
    if blocks:
        texts = [b.get_text(" ", strip=True) for b in blocks if not b.find(["li", "p", "div"])]
    else:
        texts = [t.strip() for t in cell.get_text("\n").split("\n")]
    return [t for t in texts if t]


def parse_grid(html: bytes | str, selector: str = "table") -> list[RawClass]:
    soup = BeautifulSoup(html, "lxml")
    table = soup.select_one(selector)
    if table is None:
        return []
    rows = table.find_all("tr")
    if not rows:
        return []
    headers = [h.get_text(" ", strip=True) for h in _cells(rows[0])]
    day_cols: dict[int, str] = {}
    for i, h in enumerate(headers):
        try:
            parse_day(h)
            day_cols[i] = h
        except NormalizationError:
            continue
    out: list[RawClass] = []
    for row in rows[1:]:
        for i, cell in enumerate(_cells(row)):
            if i not in day_cols:
                continue
            for entry in _entries(cell):
                try:
                    parse_time_range(entry)
                except NormalizationError:
                    continue
                out.append(
                    RawClass(day=day_cols[i], time_range=entry, title=entry, sport_hint=entry)
                )
    return out


def parse_rows(
    html: bytes | str,
    selector: str = "table",
    day_col: int = 0,
    time_col: int = 1,
    title_col: int = 2,
    coach_col: int | None = None,
) -> list[RawClass]:
    soup = BeautifulSoup(html, "lxml")
    table = soup.select_one(selector)
    if table is None:
        return []
    out: list[RawClass] = []
    current_day = ""
    for row in table.find_all("tr"):
        cells = [c.get_text(" ", strip=True) for c in _cells(row)]
        if len(cells) <= max(time_col, title_col):
            continue
        day = cells[day_col] or current_day  # rowspan-style tables leave day blank
        try:
            parse_day(day)
        except NormalizationError:
            continue  # header or junk row
        current_day = day
        out.append(
            RawClass(
                day=day,
                time_range=cells[time_col],
                title=cells[title_col],
                sport_hint=cells[title_col],
                coach=cells[coach_col]
                if coach_col is not None and coach_col < len(cells)
                else None,
            )
        )
    return out
