from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, HttpUrl
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.enums import GymMemberRole, ReviewStatus, UserRole
from app.core.schemas import ApiModel
from app.database.session import get_db
from app.modules.auth.deps import audit, current_user
from app.modules.auth.models import GymClaim, GymMember, User
from app.modules.gyms.models import Gym

router = APIRouter(tags=["account"])


class MembershipOut(ApiModel):
    gym_id: int
    gym_slug: str
    gym_name: str
    role: GymMemberRole


class MeOut(ApiModel):
    id: str
    email: str | None
    display_name: str | None
    role: UserRole
    locale: Literal["hu", "en"]
    memberships: list[MembershipOut]


class MeUpdate(BaseModel):
    display_name: str | None = Field(None, max_length=120)
    locale: str | None = Field(None, pattern="^(hu|en)$")


class ClaimIn(BaseModel):
    gym_id: int
    message: str = Field(min_length=10, max_length=2000)
    evidence_url: HttpUrl | None = None
    contact_phone: str | None = Field(None, max_length=50)


class ClaimOut(ApiModel):
    id: int
    gym_id: int
    gym_name: str
    status: ReviewStatus
    created_at: datetime
    review_note: str | None


def me_out(db: Session, user: User) -> MeOut:
    members = db.scalars(
        select(GymMember).options(joinedload(GymMember.gym)).where(GymMember.user_id == user.id)
    ).all()
    return MeOut(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        role=user.role,
        locale=user.locale,
        memberships=[
            MembershipOut(gym_id=m.gym_id, gym_slug=m.gym.slug, gym_name=m.gym.name, role=m.role)
            for m in members
        ],
    )


@router.get("/me", response_model=MeOut)
def me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return me_out(db, user)


@router.patch("/me", response_model=MeOut)
def update_me(body: MeUpdate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(user, k, v)
    db.commit()
    return me_out(db, user)


@router.delete("/me", status_code=204)
def delete_me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """GDPR erasure of FightFinder data (plans, memberships, claims). Audit entries keep
    only a null actor. The Supabase Auth account itself is deleted by the frontend via
    Supabase, or by an admin with the service key."""
    audit(db, None, "user.delete", "user", user.id)
    db.delete(user)
    db.commit()


@router.get("/me/export")
def export_me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """GDPR data export (JSON)."""
    from app.modules.planner.router import list_plans

    return {
        "profile": me_out(db, user).model_dump(),
        "plans": [p.model_dump() for p in list_plans(user, db)],
        "claims": [c.model_dump(mode="json") for c in my_claims(user, db)],
    }


@router.post("/gym-claims", response_model=ClaimOut, status_code=201)
def create_claim(body: ClaimIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    gym = db.get(Gym, body.gym_id)
    if not gym:
        raise HTTPException(404, "Gym not found")
    if db.scalar(
        select(GymMember.id).where(GymMember.user_id == user.id, GymMember.gym_id == gym.id)
    ):
        raise HTTPException(409, "You already manage this gym")
    if db.scalar(
        select(GymClaim.id).where(
            GymClaim.user_id == user.id,
            GymClaim.gym_id == gym.id,
            GymClaim.status == ReviewStatus.PENDING,
        )
    ):
        raise HTTPException(409, "A claim for this gym is already pending")
    claim = GymClaim(
        user_id=user.id,
        gym_id=gym.id,
        message=body.message,
        evidence_url=str(body.evidence_url) if body.evidence_url else None,
        contact_phone=body.contact_phone,
    )
    db.add(claim)
    audit(db, user, "claim.create", "gym", gym.id)
    db.commit()
    return ClaimOut(
        id=claim.id,
        gym_id=gym.id,
        gym_name=gym.name,
        status=claim.status,
        created_at=claim.created_at,
        review_note=None,
    )


@router.get("/me/claims", response_model=list[ClaimOut])
def my_claims(user: User = Depends(current_user), db: Session = Depends(get_db)):
    claims = db.scalars(
        select(GymClaim)
        .options(joinedload(GymClaim.gym))
        .where(GymClaim.user_id == user.id)
        .order_by(GymClaim.id.desc())
    ).all()
    return [
        ClaimOut(
            id=c.id,
            gym_id=c.gym_id,
            gym_name=c.gym.name,
            status=c.status,
            created_at=c.created_at,
            review_note=c.review_note,
        )
        for c in claims
    ]
