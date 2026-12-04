"""Saved personal weekly plans (registered users) + iCalendar subscription feed."""

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.schemas import ApiModel
from app.core.timeutil import minutes, now_local
from app.database.session import get_db
from app.modules.auth.deps import current_user
from app.modules.auth.models import User
from app.modules.gyms.models import GymLocation
from app.modules.planner.ical import build_calendar
from app.modules.planner.models import TrainingPlan, TrainingPlanItem, new_calendar_token
from app.modules.schedules.models import ClassTemplate
from app.modules.schedules.router import _class_info
from app.modules.schedules.schemas import ClassInfo
from app.modules.search.service import load_occurrences

router = APIRouter(tags=["personal-plans"])
MAX_PLANS, MAX_ITEMS = 10, 40


class PlanIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class ItemIn(BaseModel):
    class_template_id: int


class PlanItemOut(ClassInfo):
    item_id: int
    weekday: int
    start_time: str
    end_time: str
    is_active: bool


class PlanOut(ApiModel):
    id: int
    name: str
    calendar_url: str
    items: list[PlanItemOut]
    conflicts: list[tuple[int, int]]  # pairs of item ids overlapping on the same weekday
    weekly_minutes: int
    sessions: int
    rest_days: int


def _load(db: Session, user: User, plan_id: int) -> TrainingPlan:
    plan = db.scalar(
        select(TrainingPlan)
        .options(
            selectinload(TrainingPlan.items)
            .joinedload(TrainingPlanItem.template)
            .options(
                joinedload(ClassTemplate.sport),
                joinedload(ClassTemplate.location).joinedload(GymLocation.gym),
                joinedload(ClassTemplate.location).joinedload(GymLocation.district),
            )
        )
        .where(TrainingPlan.id == plan_id, TrainingPlan.user_id == user.id)
    )
    if not plan:
        raise HTTPException(404, "Plan not found")
    return plan


def _out(plan: TrainingPlan) -> PlanOut:
    from app.core.config import get_settings

    items = sorted(plan.items, key=lambda i: (i.template.weekday, i.template.start_time))
    conflicts = []
    for a_i, a in enumerate(items):
        for b in items[a_i + 1 :]:
            ta, tb = a.template, b.template
            if (
                ta.weekday == tb.weekday
                and ta.start_time < tb.end_time
                and tb.start_time < ta.end_time
            ):
                conflicts.append((a.id, b.id))
    active = [i.template for i in items if i.template.is_active]
    return PlanOut(
        id=plan.id,
        name=plan.name,
        calendar_url=f"{get_settings().public_api_url}/api/v1/calendar/{plan.calendar_token}.ics",
        items=[
            PlanItemOut(
                **_class_info(i.template),
                item_id=i.id,
                weekday=i.template.weekday,
                start_time=i.template.start_time.isoformat(timespec="minutes"),
                end_time=i.template.end_time.isoformat(timespec="minutes"),
                is_active=i.template.is_active,
            )
            for i in items
        ],
        conflicts=conflicts,
        weekly_minutes=sum(minutes(t.end_time) - minutes(t.start_time) for t in active),
        sessions=len(active),
        rest_days=7 - len({t.weekday for t in active}),
    )


@router.get("/me/plans", response_model=list[PlanOut])
def list_plans(user: User = Depends(current_user), db: Session = Depends(get_db)):
    ids = db.scalars(
        select(TrainingPlan.id).where(TrainingPlan.user_id == user.id).order_by(TrainingPlan.id)
    )
    return [_out(_load(db, user, i)) for i in ids]


@router.post("/me/plans", response_model=PlanOut, status_code=201)
def create_plan(body: PlanIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    count = len(db.scalars(select(TrainingPlan.id).where(TrainingPlan.user_id == user.id)).all())
    if count >= MAX_PLANS:
        raise HTTPException(409, f"At most {MAX_PLANS} plans")
    plan = TrainingPlan(user_id=user.id, name=body.name)
    db.add(plan)
    db.commit()
    return _out(_load(db, user, plan.id))


@router.patch("/me/plans/{plan_id}", response_model=PlanOut)
def rename_plan(
    plan_id: int, body: PlanIn, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    plan = _load(db, user, plan_id)
    plan.name = body.name
    db.commit()
    return _out(plan)


@router.delete("/me/plans/{plan_id}", status_code=204)
def delete_plan(plan_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(_load(db, user, plan_id))
    db.commit()


@router.post("/me/plans/{plan_id}/calendar-token", response_model=PlanOut)
def rotate_calendar_token(
    plan_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    """Revoke the old subscription URL (e.g. if it was shared by mistake)."""
    plan = _load(db, user, plan_id)
    plan.calendar_token = new_calendar_token()
    db.commit()
    return _out(plan)


@router.post("/me/plans/{plan_id}/items", response_model=PlanOut, status_code=201)
def add_item(
    plan_id: int, body: ItemIn, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    plan = _load(db, user, plan_id)
    t = db.get(ClassTemplate, body.class_template_id)
    if not t or not t.is_active:
        raise HTTPException(404, "Class not found")
    if any(i.class_template_id == t.id for i in plan.items):
        return _out(plan)
    if len(plan.items) >= MAX_ITEMS:
        raise HTTPException(409, f"At most {MAX_ITEMS} classes per plan")
    db.add(TrainingPlanItem(plan_id=plan.id, class_template_id=t.id))
    db.commit()
    db.expire(plan)
    return _out(_load(db, user, plan_id))


@router.delete("/me/plans/{plan_id}/items/{item_id}", response_model=PlanOut)
def remove_item(
    plan_id: int, item_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    plan = _load(db, user, plan_id)
    item = next((i for i in plan.items if i.id == item_id), None)
    if not item:
        raise HTTPException(404, "Item not found")
    plan.items.remove(item)
    db.commit()
    return _out(_load(db, user, plan_id))


@router.get("/calendar/{token}.ics", response_class=Response, include_in_schema=False)
def calendar_feed(token: str, db: Session = Depends(get_db)):
    plan = db.scalar(
        select(TrainingPlan)
        .options(
            selectinload(TrainingPlan.items)
            .joinedload(TrainingPlanItem.template)
            .options(
                joinedload(ClassTemplate.sport),
                joinedload(ClassTemplate.location).joinedload(GymLocation.gym),
            )
        )
        .where(TrainingPlan.calendar_token == token)
    )
    if not plan:
        raise HTTPException(404, "Not found")
    templates = [i.template for i in plan.items if i.template.is_active]
    today = now_local().date()
    occs = load_occurrences(
        db, templates, today - timedelta(days=7), today + timedelta(days=56), True
    )
    by_id = {t.id: t for t in templates}
    events = []
    for o in occs:
        t = by_id[o.template_id]
        events.append(
            {
                "template_id": t.id,
                "date": o.date,
                "start": o.start_time,
                "end": o.end_time,
                "summary": f"{t.sport.name_hu} – {t.location.gym.name}",
                "location": t.location.address,
                "description": "\n".join(filter(None, [t.title, o.note, "fightfinder"])),
                "cancelled": o.status == "cancelled",
            }
        )
    body = build_calendar(plan.name, events)
    return Response(
        body,
        media_type="text/calendar; charset=utf-8",
        headers={"Cache-Control": "private, max-age=900"},
    )
