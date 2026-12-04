from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.text import normalize_key
from app.database.session import get_db
from app.modules.gyms.models import Gym, GymLocation
from app.modules.gyms.schemas import (
    GymDetail,
    GymSummary,
    LocationOut,
    MapPoint,
    PlanOut,
    WeeklyClassOut,
)
from app.modules.pricing.models import MembershipPlan
from app.modules.quality.models import DataSource
from app.modules.schedules.models import ClassTemplate
from app.modules.sports.schemas import SportRef
from app.modules.sports.service import sport_ids_from_slugs_or_text

router = APIRouter(tags=["gyms"])


def _sports_by_location(db: Session, location_ids: list[int]) -> dict[int, list[SportRef]]:
    rows = db.scalars(
        select(ClassTemplate)
        .options(joinedload(ClassTemplate.sport))
        .where(ClassTemplate.location_id.in_(location_ids), ClassTemplate.is_active.is_(True))
    )
    out: dict[int, dict[str, SportRef]] = {}
    for t in rows:
        out.setdefault(t.location_id, {})[t.sport.slug] = SportRef.model_validate(t.sport)
    return {k: sorted(v.values(), key=lambda s: s.name_en) for k, v in out.items()}


def _summary(g: Gym, sports: dict[int, list[SportRef]]) -> dict:
    merged: dict[str, SportRef] = {}
    for loc in g.locations:
        for s in sports.get(loc.id, []):
            merged[s.slug] = s
    return {
        "id": g.id,
        "slug": g.slug,
        "name": g.name,
        "website": g.website,
        "logo_url": g.logo_url,
        "locations": [LocationOut.model_validate(loc) for loc in g.locations],
        "sports": sorted(merged.values(), key=lambda s: s.name_en),
    }


def _gym_query():
    return (
        select(Gym)
        .where(Gym.is_published.is_(True))
        .options(selectinload(Gym.locations).joinedload(GymLocation.district))
        .order_by(Gym.name)
    )


@router.get("/gyms", response_model=list[GymSummary])
def list_gyms(
    q: str | None = Query(None, max_length=100, description="Name search"),
    sport: list[str] | None = Query(None),
    district: list[str] | None = Query(None),
    db: Session = Depends(get_db),
):
    gyms = list(db.scalars(_gym_query()).unique())
    loc_ids = [loc.id for g in gyms for loc in g.locations]
    sports = _sports_by_location(db, loc_ids)
    if q:
        key = normalize_key(q)
        gyms = [g for g in gyms if key in normalize_key(g.name)]
    if district:
        gyms = [
            g
            for g in gyms
            if any(loc.district and loc.district.slug in district for loc in g.locations)
        ]
    if sport:
        wanted = sport_ids_from_slugs_or_text(db, sport)
        with_sport = set(
            db.scalars(
                select(GymLocation.gym_id)
                .join(ClassTemplate, ClassTemplate.location_id == GymLocation.id)
                .where(ClassTemplate.sport_id.in_(wanted), ClassTemplate.is_active.is_(True))
            )
        )
        gyms = [g for g in gyms if g.id in with_sport]
    return [_summary(g, sports) for g in gyms]


@router.get("/gyms/{slug}", response_model=GymDetail)
def get_gym(slug: str, db: Session = Depends(get_db)):
    g = db.scalar(_gym_query().where(Gym.slug == slug))
    if not g:
        raise HTTPException(404, "Gym not found")
    loc_ids = [loc.id for loc in g.locations]
    templates = db.scalars(
        select(ClassTemplate)
        .options(joinedload(ClassTemplate.sport), joinedload(ClassTemplate.location))
        .where(ClassTemplate.location_id.in_(loc_ids), ClassTemplate.is_active.is_(True))
        .order_by(ClassTemplate.weekday, ClassTemplate.start_time)
    ).all()
    plans = db.scalars(
        select(MembershipPlan)
        .where(MembershipPlan.gym_id == g.id)
        .order_by(MembershipPlan.price_huf)
    ).all()
    sources = db.scalars(
        select(DataSource.url).where(DataSource.gym_id == g.id, DataSource.url.is_not(None))
    ).all()
    return GymDetail(
        **_summary(g, _sports_by_location(db, loc_ids)),
        description_hu=g.description_hu,
        description_en=g.description_en,
        email=g.email,
        phone=g.phone,
        instagram=g.instagram,
        facebook=g.facebook,
        has_competition_team=g.has_competition_team,
        plans=[PlanOut.model_validate(p) for p in plans],
        classes=[
            WeeklyClassOut(
                id=t.id,
                title=t.title,
                sport=SportRef.model_validate(t.sport),
                location_slug=t.location.slug,
                weekday=t.weekday,
                start_time=t.start_time,
                end_time=t.end_time,
                level=t.level,
                training_type=t.training_type,
                languages=t.languages,
                coach_name=t.coach_name,
                verification_status=t.verification_status,
            )
            for t in templates
        ],
        sources=list(sources),
    )


@router.get("/map/gyms", response_model=list[MapPoint])
def map_points(sport: list[str] | None = Query(None), db: Session = Depends(get_db)):
    gyms = list(db.scalars(_gym_query()).unique())
    sports = _sports_by_location(db, [loc.id for g in gyms for loc in g.locations])
    wanted = {s for s in (sport or [])}
    points = []
    for g in gyms:
        for loc in g.locations:
            loc_sports = sports.get(loc.id, [])
            if wanted and not wanted & {s.slug for s in loc_sports}:
                continue
            points.append(
                MapPoint(
                    location_id=loc.id,
                    gym_slug=g.slug,
                    gym_name=g.name,
                    location_name=loc.name,
                    address=loc.address,
                    latitude=float(loc.latitude),
                    longitude=float(loc.longitude),
                    sports=loc_sports,
                )
            )
    return points
