"""Gym owner dashboard API. Every route checks per-gym membership (not a global role);
every write is audited and marks the data as owner-confirmed."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.enums import ExceptionKind, VerificationStatus
from app.core.schemas import ApiModel
from app.core.timeutil import BUDAPEST, now_local
from app.database.session import get_db
from app.modules.auth.deps import audit, current_user, ensure_gym_access
from app.modules.auth.models import GymMember, User
from app.modules.gyms.models import Gym, GymLocation
from app.modules.gyms.schemas import LocationOut, PlanOut
from app.modules.notifications.service import (
    dispatch,
    notify_closure,
    notify_exception,
    notify_removed,
    notify_template_change,
    snapshot,
)
from app.modules.owner.schemas import (
    ClassCreate,
    ClassPatch,
    ClosureIn,
    ClosureOut,
    ExceptionIn,
    ExceptionOut,
    GymPatch,
    MembershipPlanIn,
    OwnerClassOut,
    OwnerGymOut,
)
from app.modules.pricing.models import MembershipPlan
from app.modules.quality.models import ChangeRequest, DataReport
from app.modules.schedules.models import ClassException, ClassTemplate, LocationClosure
from app.modules.sports.models import Sport

router = APIRouter(prefix="/owner", tags=["owner"])


class OwnerGymSummary(ApiModel):
    id: int
    slug: str
    name: str
    role: str


def _now() -> datetime:
    return datetime.now(BUDAPEST)


def _class_out(t: ClassTemplate) -> OwnerClassOut:
    data = {f: getattr(t, f) for f in OwnerClassOut.model_fields if f != "sport_slug"}
    return OwnerClassOut(**data, sport_slug=t.sport.slug)


def _template(db: Session, user: User, class_id: int) -> ClassTemplate:
    t = db.scalar(
        select(ClassTemplate)
        .options(joinedload(ClassTemplate.location), joinedload(ClassTemplate.sport))
        .where(ClassTemplate.id == class_id)
    )
    if not t:
        raise HTTPException(404, "Not found")
    ensure_gym_access(db, user, t.location.gym_id)
    return t


def _location(db: Session, gym_id: int, location_id: int) -> GymLocation:
    loc = db.get(GymLocation, location_id)
    if not loc or loc.gym_id != gym_id:
        raise HTTPException(422, "Location does not belong to this gym")
    return loc


def _sport_id(db: Session, slug: str) -> int:
    sid = db.scalar(select(Sport.id).where(Sport.slug == slug))
    if sid is None:
        raise HTTPException(422, f"Unknown sport: {slug}")
    return sid


def _confirm(t: ClassTemplate) -> None:
    t.verification_status = VerificationStatus.OWNER_CONFIRMED
    t.last_verified_at = _now()


@router.get("/gyms", response_model=list[OwnerGymSummary])
def my_gyms(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(GymMember).options(joinedload(GymMember.gym)).where(GymMember.user_id == user.id)
    ).all()
    return [
        OwnerGymSummary(id=m.gym.id, slug=m.gym.slug, name=m.gym.name, role=m.role) for m in rows
    ]


@router.get("/gyms/{gym_id}", response_model=OwnerGymOut)
def gym_dashboard(gym_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ensure_gym_access(db, user, gym_id)
    gym = db.get(Gym, gym_id)
    if gym is None:
        raise HTTPException(404, "Not found")
    locations = db.scalars(
        select(GymLocation)
        .options(joinedload(GymLocation.district))
        .where(GymLocation.gym_id == gym_id)
    ).all()
    loc_ids = [loc.id for loc in locations]
    classes = db.scalars(
        select(ClassTemplate)
        .options(joinedload(ClassTemplate.sport))
        .where(ClassTemplate.location_id.in_(loc_ids))
        .order_by(ClassTemplate.is_active.desc(), ClassTemplate.weekday, ClassTemplate.start_time)
    ).all()
    today = now_local().date()
    exceptions = db.scalars(
        select(ClassException)
        .where(
            ClassException.template_id.in_([c.id for c in classes]), ClassException.date >= today
        )
        .order_by(ClassException.date)
    ).all()
    closures = db.scalars(
        select(LocationClosure)
        .where(LocationClosure.location_id.in_(loc_ids), LocationClosure.end_date >= today)
        .order_by(LocationClosure.start_date)
    ).all()
    plans = db.scalars(
        select(MembershipPlan)
        .where(MembershipPlan.gym_id == gym_id)
        .order_by(MembershipPlan.price_huf)
    ).all()
    pending = db.scalar(
        select(func.count())
        .select_from(ChangeRequest)
        .where(ChangeRequest.gym_id == gym_id, ChangeRequest.status == "pending")
    )
    reports = db.scalar(
        select(func.count())
        .select_from(DataReport)
        .where(DataReport.gym_id == gym_id, DataReport.status == "open")
    )
    active = [c for c in classes if c.is_active]
    stale = [
        c
        for c in active
        if c.verification_status in (VerificationStatus.NEEDS_REFRESH, VerificationStatus.UNCERTAIN)
    ]
    return OwnerGymOut(
        **{
            k: getattr(gym, k)
            for k in (
                "id",
                "slug",
                "name",
                "description_hu",
                "description_en",
                "website",
                "email",
                "phone",
                "instagram",
                "facebook",
                "has_competition_team",
            )
        },
        locations=[LocationOut.model_validate(loc).model_dump(mode="json") for loc in locations],
        classes=[_class_out(c) for c in classes],
        exceptions=[ExceptionOut.model_validate(e) for e in exceptions],
        closures=[ClosureOut.model_validate(c) for c in closures],
        plans=[PlanOut.model_validate(p).model_dump(mode="json") for p in plans],
        pending_changes=pending or 0,
        open_reports=reports or 0,
        stats={"weekly_classes": len(active), "needs_attention": len(stale)},
    )


@router.patch("/gyms/{gym_id}", response_model=OwnerGymOut)
def update_gym(
    gym_id: int, body: GymPatch, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    ensure_gym_access(db, user, gym_id)
    gym = db.get(Gym, gym_id)
    changes = body.model_dump(exclude_unset=True)
    for k, v in changes.items():
        setattr(gym, k, v)
    audit(db, user, "gym.update", "gym", gym_id, changes)
    db.commit()
    return gym_dashboard(gym_id, user, db)


@router.post("/gyms/{gym_id}/classes", response_model=OwnerClassOut, status_code=201)
def create_class(
    gym_id: int,
    body: ClassCreate,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    ensure_gym_access(db, user, gym_id)
    _location(db, gym_id, body.location_id)
    data = body.model_dump(exclude_unset=True, exclude={"sport_slug"})
    t = ClassTemplate(sport_id=_sport_id(db, body.sport_slug), **data)
    _confirm(t)
    db.add(t)
    db.flush()
    audit(db, user, "class.create", "class", t.id, body.model_dump(mode="json", exclude_unset=True))
    db.commit()
    return _class_out(_template(db, user, t.id))


@router.patch("/classes/{class_id}", response_model=OwnerClassOut)
def update_class(
    class_id: int,
    body: ClassPatch,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    t = _template(db, user, class_id)
    changes = body.model_dump(exclude_unset=True)
    if "location_id" in changes:
        _location(db, t.location.gym_id, changes["location_id"])
    if "sport_slug" in changes:
        t.sport_id = _sport_id(db, changes.pop("sport_slug"))
    start = changes.get("start_time", t.start_time)
    end = changes.get("end_time", t.end_time)
    if end <= start:
        raise HTTPException(422, "end_time must be after start_time")
    before = snapshot(t)
    for k, v in changes.items():
        setattr(t, k, v)
    t.is_active = True
    _confirm(t)
    audit(
        db,
        user,
        "class.update",
        "class",
        class_id,
        body.model_dump(mode="json", exclude_unset=True),
    )
    db.flush()
    notify_template_change(db, t, before, actor_id=user.id)
    db.commit()
    dispatch(db)
    db.expire_all()
    return _class_out(_template(db, user, class_id))


@router.post("/classes/{class_id}/confirm", response_model=OwnerClassOut)
def confirm_class(class_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """'Still correct' – one click to re-verify a class without editing it."""
    t = _template(db, user, class_id)
    _confirm(t)
    audit(db, user, "class.confirm", "class", class_id)
    db.commit()
    return _class_out(t)


@router.post("/gyms/{gym_id}/confirm-all", response_model=OwnerGymOut)
def confirm_all(gym_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ensure_gym_access(db, user, gym_id)
    rows = db.scalars(
        select(ClassTemplate)
        .join(ClassTemplate.location)
        .where(GymLocation.gym_id == gym_id, ClassTemplate.is_active.is_(True))
    ).all()
    for t in rows:
        _confirm(t)
    audit(db, user, "class.confirm_all", "gym", gym_id, {"count": len(rows)})
    db.commit()
    return gym_dashboard(gym_id, user, db)


@router.delete("/classes/{class_id}", status_code=204)
def deactivate_class(
    class_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    """Soft delete: history, saved plans and audit references stay intact."""
    t = _template(db, user, class_id)
    was_active = t.is_active
    t.is_active = False
    audit(db, user, "class.deactivate", "class", class_id)
    if was_active:
        notify_removed(db, [t.id], actor_id=user.id)
    db.commit()
    dispatch(db)


@router.post("/classes/{class_id}/exceptions", response_model=ExceptionOut, status_code=201)
def add_exception(
    class_id: int,
    body: ExceptionIn,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    t = _template(db, user, class_id)
    if body.date < now_local().date():
        raise HTTPException(422, "date is in the past")
    if body.date.weekday() != t.weekday:
        raise HTTPException(422, "this class does not take place on that date")
    ex = db.scalar(
        select(ClassException).where(
            ClassException.template_id == t.id, ClassException.date == body.date
        )
    )
    if ex is None:
        ex = ClassException(template_id=t.id, date=body.date, kind=body.kind)
        db.add(ex)
    ex.kind = body.kind
    ex.reason = body.reason
    modified = body.kind == ExceptionKind.MODIFIED
    ex.new_start_time = body.new_start_time if modified else None
    ex.new_end_time = body.new_end_time if modified else None
    ex.new_coach_name = body.new_coach_name if modified else None
    start = ex.new_start_time or t.start_time
    end = ex.new_end_time or t.end_time
    if modified and end <= start:
        raise HTTPException(422, "end must be after start")
    db.flush()
    audit(db, user, f"exception.{body.kind}", "class", class_id, body.model_dump(mode="json"))
    notify_exception(
        db,
        t,
        body.date,
        body.kind,
        reason=body.reason,
        new_start=ex.new_start_time,
        new_end=ex.new_end_time,
        new_coach=ex.new_coach_name,
        actor_id=user.id,
    )
    db.commit()
    dispatch(db)
    return ExceptionOut.model_validate(ex)


@router.delete("/exceptions/{exception_id}", status_code=204)
def delete_exception(
    exception_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    ex = db.get(ClassException, exception_id)
    if not ex:
        raise HTTPException(404, "Not found")
    _template(db, user, ex.template_id)  # access check
    audit(db, user, "exception.delete", "class", ex.template_id, {"date": ex.date.isoformat()})
    db.delete(ex)
    db.commit()


@router.post("/gyms/{gym_id}/closures", response_model=ClosureOut, status_code=201)
def add_closure(
    gym_id: int, body: ClosureIn, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    ensure_gym_access(db, user, gym_id)
    loc = _location(db, gym_id, body.location_id)
    c = LocationClosure(**body.model_dump())
    db.add(c)
    db.flush()
    audit(db, user, "closure.create", "location", body.location_id, body.model_dump(mode="json"))
    if c.end_date >= now_local().date():
        notify_closure(db, loc, c.start_date, c.end_date, c.reason, actor_id=user.id)
    db.commit()
    dispatch(db)
    return ClosureOut.model_validate(c)


@router.delete("/closures/{closure_id}", status_code=204)
def delete_closure(
    closure_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    c = db.get(LocationClosure, closure_id)
    if not c:
        raise HTTPException(404, "Not found")
    loc = db.get(GymLocation, c.location_id)
    ensure_gym_access(db, user, loc.gym_id)
    audit(db, user, "closure.delete", "location", c.location_id)
    db.delete(c)
    db.commit()


@router.post("/gyms/{gym_id}/plans", response_model=PlanOut, status_code=201)
def add_plan(
    gym_id: int,
    body: MembershipPlanIn,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    ensure_gym_access(db, user, gym_id)
    p = MembershipPlan(gym_id=gym_id, **body.model_dump())
    db.add(p)
    db.flush()
    audit(db, user, "plan.create", "gym", gym_id, body.model_dump(mode="json"))
    db.commit()
    return PlanOut.model_validate(p)


@router.put("/plans/{plan_id}", response_model=PlanOut)
def update_plan(
    plan_id: int,
    body: MembershipPlanIn,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    p = db.get(MembershipPlan, plan_id)
    if not p:
        raise HTTPException(404, "Not found")
    ensure_gym_access(db, user, p.gym_id)
    for k, v in body.model_dump().items():
        setattr(p, k, v)
    audit(db, user, "plan.update", "plan", plan_id, body.model_dump(mode="json"))
    db.commit()
    return PlanOut.model_validate(p)


@router.delete("/plans/{plan_id}", status_code=204)
def delete_plan(plan_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.get(MembershipPlan, plan_id)
    if not p:
        raise HTTPException(404, "Not found")
    ensure_gym_access(db, user, p.gym_id)
    audit(db, user, "plan.delete", "plan", plan_id)
    db.delete(p)
    db.commit()
