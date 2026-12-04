from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.modules.gyms.models import Gym
from app.modules.pricing.models import MembershipPlan
from app.modules.pricing.optimizer import PlanData, optimize_gym

router = APIRouter(prefix="/memberships", tags=["pricing"])


class GymUsage(BaseModel):
    gym_slug: str
    sessions_per_month: int = Field(ge=0, le=62)
    sports: list[str] = []


class MembershipRequest(BaseModel):
    usage: list[GymUsage] = Field(min_length=1, max_length=20)
    student: bool = False


class PurchaseOut(BaseModel):
    plan_id: int
    name: str
    quantity: int
    unit_price_huf: Decimal
    total_huf: Decimal


class SolutionOut(BaseModel):
    label: str
    total_huf: Decimal
    purchases: list[PurchaseOut]


class GymResultOut(BaseModel):
    gym_slug: str
    sessions_per_month: int
    best: SolutionOut | None
    alternatives: list[SolutionOut]
    savings_vs_drop_in_huf: Decimal | None


class MembershipResponse(BaseModel):
    total_huf: Decimal | None
    gyms: list[GymResultOut]


def plan_data(p: MembershipPlan) -> PlanData:
    return PlanData(
        p.id,
        p.name,
        p.kind,
        Decimal(p.price_huf),
        p.sessions,
        p.validity_days,
        tuple(p.sport_slugs or ()),
        p.is_student,
    )


def _sol(s) -> SolutionOut:
    return SolutionOut(
        label=s.label,
        total_huf=s.total,
        purchases=[
            PurchaseOut(
                plan_id=p.plan_id,
                name=p.name,
                quantity=p.quantity,
                unit_price_huf=p.unit_price,
                total_huf=p.total,
            )
            for p in s.purchases
        ],
    )


@router.post("/optimize", response_model=MembershipResponse)
def optimize(req: MembershipRequest, db: Session = Depends(get_db)):
    results: list[GymResultOut] = []
    total: Decimal | None = Decimal(0)
    for u in req.usage:
        gym = db.scalar(select(Gym).where(Gym.slug == u.gym_slug))
        if not gym:
            raise HTTPException(404, f"Gym not found: {u.gym_slug}")
        plans = [
            plan_data(p)
            for p in db.scalars(select(MembershipPlan).where(MembershipPlan.gym_id == gym.id))
        ]
        r = optimize_gym(u.sessions_per_month, plans, set(u.sports), req.student)
        if r.best is None:
            total = None
        elif total is not None:
            total += r.best.total
        results.append(
            GymResultOut(
                gym_slug=u.gym_slug,
                sessions_per_month=u.sessions_per_month,
                best=_sol(r.best) if r.best else None,
                alternatives=[_sol(a) for a in r.alternatives],
                savings_vs_drop_in_huf=r.savings_vs_drop_in,
            )
        )
    return MembershipResponse(total_huf=total, gyms=results)
