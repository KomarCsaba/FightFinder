"""Derive concrete, dated class sessions from recurring templates.

Pure functions over plain data so they are trivially testable; the DB layer only
loads templates/exceptions/closures and calls `expand`.
"""

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, time, timedelta

from app.core.enums import ExceptionKind


@dataclass(frozen=True)
class TemplateData:
    id: int
    location_id: int
    weekday: int
    start_time: time
    end_time: time
    interval_weeks: int = 1
    valid_from: date | None = None
    valid_until: date | None = None
    coach_name: str | None = None


@dataclass(frozen=True)
class ExceptionData:
    template_id: int
    date: date
    kind: ExceptionKind
    new_start_time: time | None = None
    new_end_time: time | None = None
    new_coach_name: str | None = None
    reason: str | None = None


@dataclass(frozen=True)
class ClosureData:
    location_id: int
    start_date: date
    end_date: date
    reason: str | None = None


@dataclass
class Occurrence:
    template_id: int
    date: date
    start_time: time
    end_time: time
    coach_name: str | None
    status: str = "scheduled"  # scheduled | modified | cancelled
    note: str | None = None
    original_start_time: time | None = field(default=None)


def _first_on_or_after(start: date, weekday: int) -> date:
    return start + timedelta(days=(weekday - start.weekday()) % 7)


def template_dates(t: TemplateData, start: date, end: date) -> Iterable[date]:
    lo = max(start, t.valid_from) if t.valid_from else start
    hi = min(end, t.valid_until) if t.valid_until else end
    if lo > hi:
        return
    d = _first_on_or_after(lo, t.weekday)
    if t.interval_weeks > 1:
        # Align to the anchor week so bi-weekly classes stay on the right weeks.
        anchor = _first_on_or_after(t.valid_from or date(2024, 1, 1), t.weekday)
        weeks_off = ((d - anchor).days // 7) % t.interval_weeks
        if weeks_off:
            d += timedelta(weeks=t.interval_weeks - weeks_off)
    step = timedelta(weeks=t.interval_weeks)
    while d <= hi:
        yield d
        d += step


def expand(
    templates: Iterable[TemplateData],
    exceptions: Iterable[ExceptionData],
    closures: Iterable[ClosureData],
    start: date,
    end: date,
    include_cancelled: bool = True,
) -> list[Occurrence]:
    exc = {(e.template_id, e.date): e for e in exceptions}
    closures_by_loc: dict[int, list[ClosureData]] = {}
    for c in closures:
        closures_by_loc.setdefault(c.location_id, []).append(c)

    out: list[Occurrence] = []
    for t in templates:
        for d in template_dates(t, start, end):
            occ = Occurrence(t.id, d, t.start_time, t.end_time, t.coach_name)
            closure = next(
                (
                    c
                    for c in closures_by_loc.get(t.location_id, [])
                    if c.start_date <= d <= c.end_date
                ),
                None,
            )
            e = exc.get((t.id, d))
            if closure:
                occ.status, occ.note = "cancelled", closure.reason
            elif e and e.kind == ExceptionKind.CANCELLED:
                occ.status, occ.note = "cancelled", e.reason
            elif e and e.kind == ExceptionKind.MODIFIED:
                occ.status, occ.note = "modified", e.reason
                if e.new_start_time and e.new_start_time != t.start_time:
                    occ.original_start_time = t.start_time
                occ.start_time = e.new_start_time or t.start_time
                occ.end_time = e.new_end_time or t.end_time
                occ.coach_name = e.new_coach_name or t.coach_name
            if occ.status == "cancelled" and not include_cancelled:
                continue
            out.append(occ)
    out.sort(key=lambda o: (o.date, o.start_time, o.template_id))
    return out
