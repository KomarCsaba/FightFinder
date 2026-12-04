"""POST /plans/optimize – synchronous for the MVP (CP-SAT with a 5 s cap). It moves to a
Celery job + GET /optimization-jobs/{id} once the candidate set grows city-wide."""

from datetime import time
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.enums import SkillLevel
from app.core.timeutil import minutes
from app.database.session import get_db
from app.modules.gyms.models import GymLocation
from app.modules.optimizer.planner import BusyBlock, Candidate, PlannerRequest, solve
from app.modules.pricing.models import MembershipPlan
from app.modules.pricing.router import plan_data
from app.modules.routing.estimator import TravelTimeEstimator, get_estimator
from app.modules.schedules.models import ClassTemplate
from app.modules.sports.service import sport_ids_from_slugs_or_text

router = APIRouter(prefix="/plans", tags=["planner"])


class BusyIn(BaseModel):
    weekday: int = Field(ge=0, le=6)
    start: time
    end: time


class OptimizeRequest(BaseModel):
    sports: list[str] = Field(min_length=1, max_length=10)
    sessions_per_week: int = Field(ge=1, le=14)
    max_monthly_cost_huf: Decimal | None = Field(None, ge=0)
    max_travel_minutes: int | None = Field(None, ge=1, le=180)
    origin_lat: float | None = Field(None, ge=-90, le=90)
    origin_lng: float | None = Field(None, ge=-180, le=180)
    levels: list[SkillLevel] | None = None
    min_rest_days: int = Field(1, ge=0, le=6)
    max_per_day: int = Field(2, ge=1, le=3)
    busy: list[BusyIn] = []
    preferred_gyms: list[str] = []
    student: bool = False
    variants: list[str] = ["best_match", "cheapest", "least_travel"]

    @model_validator(mode="after")
    def _check(self):
        if (self.origin_lat is None) != (self.origin_lng is None):
            raise ValueError("origin_lat and origin_lng must be given together")
        if self.max_travel_minutes is not None and self.origin_lat is None:
            raise ValueError("max_travel_minutes requires an origin")
        unknown = set(self.variants) - {"best_match", "cheapest", "least_travel"}
        if unknown:
            raise ValueError(f"unknown variants: {sorted(unknown)}")
        return self


class PlannedOut(BaseModel):
    template_id: int
    title: str
    sport_slug: str
    gym_slug: str
    gym_name: str
    weekday: int
    start_time: time
    end_time: time


class VariantOut(BaseModel):
    variant: Literal["best_match", "cheapest", "least_travel"]
    status: str
    monthly_cost_huf: Decimal
    weekly_travel_minutes: int
    sessions: int
    classes: list[PlannedOut]


@router.post("/optimize", response_model=list[VariantOut])
def optimize(
    req: OptimizeRequest,
    db: Session = Depends(get_db),
    estimator: TravelTimeEstimator = Depends(get_estimator),
):
    sport_ids = sport_ids_from_slugs_or_text(db, req.sports)
    if not sport_ids:
        raise HTTPException(422, "No known sport in request")
    q = (
        select(ClassTemplate)
        .options(
            joinedload(ClassTemplate.location).joinedload(GymLocation.gym),
            joinedload(ClassTemplate.sport),
        )
        .where(
            ClassTemplate.is_active.is_(True),
            ClassTemplate.sport_id.in_(sport_ids),
            ClassTemplate.interval_weeks == 1,
        )
    )
    if req.levels:
        q = q.where(ClassTemplate.level.in_([*req.levels, SkillLevel.ALL]))
    templates = {t.id: t for t in db.scalars(q).unique()}
    origin = (req.origin_lat, req.origin_lng) if req.origin_lat is not None else None
    cands = []
    for t in templates.values():
        loc = t.location
        lat, lon = float(loc.latitude), float(loc.longitude)
        travel = estimator.estimate(origin[0], origin[1], lat, lon).minutes if origin else 0
        cands.append(
            Candidate(
                template_id=t.id,
                gym_id=loc.gym_id,
                location_id=loc.id,
                sport_slug=t.sport.slug,
                weekday=t.weekday,
                start_min=minutes(t.start_time),
                end_min=minutes(t.end_time),
                lat=lat,
                lon=lon,
                travel_from_origin_min=travel,
                preferred=loc.gym.slug in req.preferred_gyms,
            )
        )
    gym_ids = {c.gym_id for c in cands}
    plans_by_gym: dict[int, list] = {}
    for p in db.scalars(select(MembershipPlan).where(MembershipPlan.gym_id.in_(gym_ids))):
        plans_by_gym.setdefault(p.gym_id, []).append(plan_data(p))

    preq = PlannerRequest(
        candidates=cands,
        plans_by_gym=plans_by_gym,
        sessions_per_week=req.sessions_per_week,
        max_monthly_cost=req.max_monthly_cost_huf,
        max_travel_minutes=req.max_travel_minutes,
        min_rest_days=req.min_rest_days,
        max_per_day=req.max_per_day,
        busy=[BusyBlock(b.weekday, minutes(b.start), minutes(b.end)) for b in req.busy],
        student=req.student,
    )
    out: list[VariantOut] = []
    seen: set[tuple[int, ...]] = set()
    for v in req.variants:
        r = solve(preq, estimator, v)
        key = tuple(c.template_id for c in r.classes)
        if r.classes and key in seen:
            continue  # identical to an earlier variant
        seen.add(key)
        out.append(
            VariantOut(
                variant=v,
                status=r.status,
                monthly_cost_huf=r.monthly_cost,
                weekly_travel_minutes=r.weekly_travel_minutes,
                sessions=len(r.classes),
                classes=[
                    PlannedOut(
                        template_id=c.template_id,
                        title=templates[c.template_id].title,
                        sport_slug=templates[c.template_id].sport.slug,
                        gym_slug=templates[c.template_id].location.gym.slug,
                        gym_name=templates[c.template_id].location.gym.name,
                        weekday=c.weekday,
                        start_time=templates[c.template_id].start_time,
                        end_time=templates[c.template_id].end_time,
                    )
                    for c in r.classes
                ],
            )
        )
    return out
