from datetime import date, time, timedelta
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.enums import AgeGroup, SkillLevel, TrainingType
from app.core.timeutil import now_local
from app.database.session import get_db
from app.modules.gyms.models import GymLocation
from app.modules.routing.estimator import TravelTimeEstimator, get_estimator
from app.modules.schedules.models import ClassTemplate
from app.modules.schedules.schemas import (
    ClassDetail,
    OccurrenceOut,
    SearchResponse,
    WeeklyDay,
    WeeklyResponse,
)
from app.modules.search.service import SearchFilters, SearchHit, load_occurrences, search

router = APIRouter(tags=["schedules"])

WEEKDAYS = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6,
    "hetfo": 0,
    "kedd": 1,
    "szerda": 2,
    "csutortok": 3,
    "pentek": 4,
    "szombat": 5,
    "vasarnap": 6,
}
MAX_RANGE_DAYS = 62


def _csv(values: list[str] | None) -> list[str] | None:
    """Accept both ?sports=a,b and ?sports=a&sports=b (shareable URLs)."""
    if not values:
        return None
    out = [v.strip() for item in values for v in item.split(",") if v.strip()]
    return out or None


def _class_info(t: ClassTemplate) -> dict:
    loc: GymLocation = t.location
    return {
        "template_id": t.id,
        "title": t.title,
        "sport": t.sport,
        "gym": loc.gym,
        "location": loc,
        "level": t.level,
        "age_group": t.age_group,
        "training_type": t.training_type,
        "languages": t.languages,
        "trial": t.trial,
        "booking_required": t.booking_required,
        "capacity": t.capacity,
        "coach_name": t.coach_name,
        "verification_status": t.verification_status,
        "last_verified_at": t.last_verified_at,
    }


def hit_out(h: SearchHit) -> OccurrenceOut:
    o = h.occurrence
    return OccurrenceOut(
        **_class_info(h.template),
        date=o.date,
        start_time=o.start_time,
        end_time=o.end_time,
        status=o.status,
        note=o.note,
        original_start_time=o.original_start_time,
        travel=h.travel.__dict__ if h.travel else None,
        drop_in_price_huf=h.drop_in_price,
    )


def search_filters(
    sports: Annotated[
        list[str] | None, Query(description="Sport slugs or names, comma separated")
    ] = None,
    day: Annotated[
        list[str] | None, Query(description="Weekday names (en/hu), comma separated")
    ] = None,
    date_from: date | None = None,
    date_to: date | None = None,
    start_after: time | None = None,
    end_before: time | None = None,
    level: Annotated[list[SkillLevel] | None, Query()] = None,
    training_type: Annotated[list[TrainingType] | None, Query()] = None,
    age_group: AgeGroup | None = None,
    district: Annotated[list[str] | None, Query()] = None,
    gym: str | None = None,
    language: str | None = Query(None, max_length=5),
    trial: bool | None = None,
    free_trial: bool | None = None,
    gear_rental: bool | None = None,
    accepted_pass: str | None = Query(None, max_length=40),
    verified_only: bool = False,
    include_cancelled: bool = False,
    lat: float | None = Query(None, ge=-90, le=90),
    lng: float | None = Query(None, ge=-180, le=180),
    max_travel_minutes: int | None = Query(None, ge=1, le=240),
    max_price: Decimal | None = Query(None, ge=0),
    sort: str = Query("start", pattern="^(start|travel|price)$"),
) -> SearchFilters:
    today = now_local().date()
    start = date_from or today
    end = date_to or (start + timedelta(days=6))
    if end < start:
        raise HTTPException(422, "date_to must not be before date_from")
    if (end - start).days > MAX_RANGE_DAYS:
        raise HTTPException(422, f"Date range is limited to {MAX_RANGE_DAYS} days")
    weekdays = None
    if day_list := _csv(day):
        try:
            weekdays = [WEEKDAYS[d.lower()] for d in day_list]
        except KeyError as e:
            raise HTTPException(422, f"Unknown weekday: {e.args[0]}") from None
    if (lat is None) != (lng is None):
        raise HTTPException(422, "lat and lng must be given together")
    if max_travel_minutes is not None and lat is None:
        raise HTTPException(422, "max_travel_minutes requires lat/lng")
    return SearchFilters(
        date_from=start,
        date_to=end,
        sports=_csv(sports),
        weekdays=weekdays,
        start_after=start_after,
        end_before=end_before,
        levels=level,
        training_types=training_type,
        age_group=age_group,
        districts=_csv(district),
        gym_slug=gym,
        language=language,
        trial=trial,
        free_trial=free_trial,
        gear_rental=gear_rental,
        accepted_pass=accepted_pass,
        verified_only=verified_only,
        include_cancelled=include_cancelled,
        origin=(lat, lng) if lat is not None and lng is not None else None,
        max_travel_minutes=max_travel_minutes,
        max_drop_in_price=max_price,
        sort=sort,
    )


@router.get("/classes", response_model=SearchResponse)
def search_classes(
    f: SearchFilters = Depends(search_filters),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    estimator: TravelTimeEstimator = Depends(get_estimator),
):
    hits = search(db, f, estimator)
    return SearchResponse(
        total=len(hits), items=[hit_out(h) for h in hits[offset : offset + limit]]
    )


@router.get("/classes/{template_id}", response_model=ClassDetail)
def get_class(template_id: int, db: Session = Depends(get_db)):
    t = db.scalar(
        select(ClassTemplate)
        .options(
            joinedload(ClassTemplate.sport),
            joinedload(ClassTemplate.location).joinedload(GymLocation.gym),
            joinedload(ClassTemplate.location).joinedload(GymLocation.district),
        )
        .where(ClassTemplate.id == template_id)
    )
    if not t:
        raise HTTPException(404, "Class not found")
    today = now_local().date()
    occs = load_occurrences(db, [t], today, today + timedelta(days=27), include_cancelled=True)
    return ClassDetail(
        **_class_info(t),
        weekday=t.weekday,
        start_time=t.start_time,
        end_time=t.end_time,
        valid_from=t.valid_from,
        valid_until=t.valid_until,
        notes=t.notes,
        upcoming=[hit_out(SearchHit(o, t, None, None)) for o in occs],
    )


@router.get("/schedules/weekly", response_model=WeeklyResponse)
def weekly(
    week_start: date | None = Query(
        None, description="Any date in the week; defaults to this week"
    ),
    f: SearchFilters = Depends(search_filters),
    db: Session = Depends(get_db),
    estimator: TravelTimeEstimator = Depends(get_estimator),
):
    anchor = week_start or now_local().date()
    monday = anchor - timedelta(days=anchor.weekday())
    f.date_from, f.date_to, f.include_cancelled = monday, monday + timedelta(days=6), True
    hits = search(db, f, estimator)
    days = [WeeklyDay(weekday=i, date=monday + timedelta(days=i), items=[]) for i in range(7)]
    for h in hits:
        days[h.occurrence.date.weekday()].items.append(hit_out(h))
    return WeeklyResponse(week_start=monday, days=days)
