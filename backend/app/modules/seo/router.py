"""Data for indexable landing pages and the sitemap.

Only combinations that have real content are listed (no thin or empty pages):
a sport page needs at least one active class, a sport × district page too.
Parent sports include their sub-styles (a Muay Thai class counts for Kickboxing)."""

from collections import defaultdict
from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.modules.geography.models import District
from app.modules.gyms.models import Gym, GymLocation
from app.modules.schedules.models import ClassTemplate
from app.modules.sports.models import Sport

router = APIRouter(prefix="/seo", tags=["seo"])

MIN_CLASSES = 1


class LandingPage(BaseModel):
    sport: str
    district: str | None
    classes: int
    gyms: int


class GymEntry(BaseModel):
    slug: str
    updated_at: datetime | None


class SeoIndex(BaseModel):
    landing_pages: list[LandingPage]
    gyms: list[GymEntry]
    sports: list[str]


@router.get("/index", response_model=SeoIndex)
def seo_index(db: Session = Depends(get_db)):
    sports = {s.id: s for s in db.scalars(select(Sport))}

    def lineage(sport_id: int) -> list[str]:
        out, s = [], sports.get(sport_id)
        while s is not None:
            out.append(s.slug)
            s = sports.get(s.parent_id) if s.parent_id else None
        return out

    rows = db.execute(
        select(ClassTemplate.id, ClassTemplate.sport_id, Gym.id, District.slug)
        .join(GymLocation, ClassTemplate.location_id == GymLocation.id)
        .join(Gym, GymLocation.gym_id == Gym.id)
        .outerjoin(District, GymLocation.district_id == District.id)
        .where(ClassTemplate.is_active.is_(True))
    ).all()
    classes: dict[tuple[str, str | None], set[int]] = defaultdict(set)
    gyms: dict[tuple[str, str | None], set[int]] = defaultdict(set)
    for class_id, sport_id, gym_id, district in rows:
        for slug in lineage(sport_id):
            for key in ((slug, None), (slug, district)) if district else ((slug, None),):
                classes[key].add(class_id)
                gyms[key].add(gym_id)
    pages = [
        LandingPage(sport=s, district=d, classes=len(ids), gyms=len(gyms[(s, d)]))
        for (s, d), ids in classes.items()
        if len(ids) >= MIN_CLASSES
    ]
    pages.sort(key=lambda p: (p.sport, p.district or ""))
    gym_rows = db.execute(select(Gym.slug, Gym.updated_at).order_by(Gym.slug)).all()
    return SeoIndex(
        landing_pages=pages,
        gyms=[GymEntry(slug=s, updated_at=u) for s, u in gym_rows],
        sports=sorted(s.slug for s in sports.values()),
    )
