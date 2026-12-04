"""Platform administration: moderation queues (moderator+), gym claims, data sources,
users and the audit log (admin)."""

from datetime import date, datetime, time
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

import app.collectors.adapters  # noqa: F401  (registers adapters)
from app.collectors.base import REGISTRY
from app.core.enums import GymMemberRole, ReviewStatus, UserRole, VerificationStatus
from app.core.schemas import ApiModel
from app.core.timeutil import BUDAPEST
from app.database.session import get_db
from app.modules.auth.deps import audit, require_role
from app.modules.auth.models import AuditLog, GymClaim, GymMember, User
from app.modules.gyms.models import Gym
from app.modules.notifications.service import (
    dispatch,
    notify_removed,
    notify_template_change,
    snapshot,
)
from app.modules.quality.models import ChangeRequest, DataReport, DataSource
from app.modules.schedules.models import ClassTemplate

router = APIRouter(prefix="/admin", tags=["admin"])
moderator = require_role(UserRole.MODERATOR)
admin = require_role(UserRole.ADMIN)


def _now() -> datetime:
    return datetime.now(BUDAPEST)


class ReviewIn(BaseModel):
    note: str | None = Field(None, max_length=2000)


# ---------- dashboard ----------


@router.get("/stats")
def stats(_: User = Depends(moderator), db: Session = Depends(get_db)):
    def count(model, *where):
        return db.scalar(select(func.count()).select_from(model).where(*where)) or 0

    by_status = dict(
        db.execute(
            select(ClassTemplate.verification_status, func.count())
            .where(ClassTemplate.is_active.is_(True))
            .group_by(ClassTemplate.verification_status)
        ).all()
    )
    return {
        "classes_by_status": {s.value: by_status.get(s.value, 0) for s in VerificationStatus},
        "gyms": count(Gym),
        "pending_changes": count(ChangeRequest, ChangeRequest.status == "pending"),
        "open_reports": count(DataReport, DataReport.status == "open"),
        "pending_claims": count(GymClaim, GymClaim.status == ReviewStatus.PENDING),
        "failing_sources": count(
            DataSource,
            DataSource.is_active.is_(True),
            DataSource.last_status.in_(["error", "suspicious"]),
        ),
    }


# ---------- change requests ----------


class ChangeRequestOut(ApiModel):
    id: int
    gym_id: int
    gym_name: str
    action: str
    class_template_id: int | None
    class_title: str | None
    current: dict | None
    payload: dict
    status: str
    reason: str | None
    created_at: datetime


APPLICABLE = {"title", "coach_name", "level", "training_type", "start_time", "end_time"}


def _cr_out(db: Session, cr: ChangeRequest) -> ChangeRequestOut:
    t = db.get(ClassTemplate, cr.class_template_id) if cr.class_template_id else None
    gym = db.get(Gym, cr.gym_id)
    current = None
    if t:
        current = {
            k: (v.isoformat() if isinstance(v, time) else v)
            for k in APPLICABLE
            if (v := getattr(t, k)) is not None or True
        }
    return ChangeRequestOut(
        id=cr.id,
        gym_id=cr.gym_id,
        gym_name=gym.name if gym else "?",
        action=cr.action,
        class_template_id=cr.class_template_id,
        class_title=t.title if t else None,
        current=current,
        payload=cr.payload,
        status=cr.status,
        reason=cr.reason,
        created_at=cr.created_at,
    )


@router.get("/change-requests", response_model=list[ChangeRequestOut])
def list_change_requests(
    status: Literal["pending", "approved", "rejected"] = "pending",
    _: User = Depends(moderator),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(ChangeRequest)
        .where(ChangeRequest.status == status)
        .order_by(ChangeRequest.created_at)
        .limit(200)
    ).all()
    return [_cr_out(db, cr) for cr in rows]


def _pending_cr(db: Session, cr_id: int) -> ChangeRequest:
    cr = db.get(ChangeRequest, cr_id)
    if not cr:
        raise HTTPException(404, "Not found")
    if cr.status != "pending":
        raise HTTPException(409, "Already reviewed")
    return cr


@router.post("/change-requests/{cr_id}/approve", response_model=ChangeRequestOut)
def approve_change(
    cr_id: int,
    body: ReviewIn | None = None,
    user: User = Depends(moderator),
    db: Session = Depends(get_db),
):
    cr = _pending_cr(db, cr_id)
    t = db.get(ClassTemplate, cr.class_template_id) if cr.class_template_id else None
    if t is None:
        raise HTTPException(409, "Class no longer exists")
    before = snapshot(t)
    if cr.action == "deactivate":
        t.is_active = False
    elif cr.action == "update":
        for k, v in cr.payload.items():
            if k not in APPLICABLE:
                continue
            setattr(t, k, time.fromisoformat(v) if k.endswith("_time") and v else v)
        if t.end_time <= t.start_time:
            raise HTTPException(422, "Resulting times are invalid")
        t.verification_status = VerificationStatus.SOURCE_VERIFIED
        t.last_verified_at = _now()
    else:
        raise HTTPException(422, f"Unsupported action {cr.action}")
    cr.status, cr.reviewed_by, cr.reviewed_at = "approved", user.id, _now()
    audit(
        db, user, "change.approve", "change_request", cr.id, {"note": body.note if body else None}
    )
    db.flush()
    if cr.action == "deactivate":
        notify_removed(db, [t.id])
    else:
        notify_template_change(db, t, before)
    db.commit()
    dispatch(db)
    return _cr_out(db, cr)


@router.post("/change-requests/{cr_id}/reject", response_model=ChangeRequestOut)
def reject_change(
    cr_id: int,
    body: ReviewIn | None = None,
    user: User = Depends(moderator),
    db: Session = Depends(get_db),
):
    cr = _pending_cr(db, cr_id)
    if cr.action == "deactivate" and cr.class_template_id:
        # Moderator checked: the class still exists -> it is trustworthy again.
        t = db.get(ClassTemplate, cr.class_template_id)
        if t and t.verification_status == VerificationStatus.UNCERTAIN:
            t.verification_status = VerificationStatus.SOURCE_VERIFIED
            t.last_verified_at = _now()
    cr.status, cr.reviewed_by, cr.reviewed_at = "rejected", user.id, _now()
    audit(db, user, "change.reject", "change_request", cr.id, {"note": body.note if body else None})
    db.commit()
    return _cr_out(db, cr)


# ---------- user reports ----------


class ReportOut(ApiModel):
    id: int
    gym_id: int | None
    class_template_id: int | None
    category: str
    message: str
    status: str
    resolution_note: str | None
    created_at: datetime


class ReportResolve(BaseModel):
    status: Literal["resolved", "dismissed"]
    note: str | None = Field(None, max_length=2000)
    mark_uncertain: bool = False  # flag the class while it is being checked


@router.get("/reports", response_model=list[ReportOut])
def list_reports(
    status: Literal["open", "resolved", "dismissed"] = "open",
    _: User = Depends(moderator),
    db: Session = Depends(get_db),
):
    # contact_email is deliberately not returned in lists (data minimisation).
    return db.scalars(
        select(DataReport)
        .where(DataReport.status == status)
        .order_by(DataReport.created_at)
        .limit(200)
    ).all()


@router.post("/reports/{report_id}", response_model=ReportOut)
def resolve_report(
    report_id: int,
    body: ReportResolve,
    user: User = Depends(moderator),
    db: Session = Depends(get_db),
):
    r = db.get(DataReport, report_id)
    if not r:
        raise HTTPException(404, "Not found")
    if body.mark_uncertain and r.class_template_id:
        t = db.get(ClassTemplate, r.class_template_id)
        if t:
            t.verification_status = VerificationStatus.UNCERTAIN
    r.status, r.resolution_note = body.status, body.note
    audit(db, user, f"report.{body.status}", "report", r.id)
    db.commit()
    return r


# ---------- gym claims (admin) ----------


class ClaimAdminOut(ApiModel):
    id: int
    gym_id: int
    gym_name: str
    user_id: str
    user_email: str | None
    message: str
    evidence_url: str | None
    contact_phone: str | None
    status: str
    created_at: datetime


@router.get("/claims", response_model=list[ClaimAdminOut])
def list_claims(
    status: Literal["pending", "approved", "rejected"] = "pending",
    _: User = Depends(admin),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(GymClaim)
        .options(joinedload(GymClaim.gym), joinedload(GymClaim.user))
        .where(GymClaim.status == status)
        .order_by(GymClaim.created_at)
    ).all()
    return [
        ClaimAdminOut(
            id=c.id,
            gym_id=c.gym_id,
            gym_name=c.gym.name,
            user_id=c.user_id,
            user_email=c.user.email,
            message=c.message,
            evidence_url=c.evidence_url,
            contact_phone=c.contact_phone,
            status=c.status,
            created_at=c.created_at,
        )
        for c in rows
    ]


def _pending_claim(db: Session, claim_id: int) -> GymClaim:
    c = db.get(GymClaim, claim_id)
    if not c:
        raise HTTPException(404, "Not found")
    if c.status != ReviewStatus.PENDING:
        raise HTTPException(409, "Already reviewed")
    return c


@router.post("/claims/{claim_id}/approve", status_code=204)
def approve_claim(
    claim_id: int,
    body: ReviewIn | None = None,
    user: User = Depends(admin),
    db: Session = Depends(get_db),
):
    c = _pending_claim(db, claim_id)
    exists = db.scalar(
        select(GymMember.id).where(GymMember.user_id == c.user_id, GymMember.gym_id == c.gym_id)
    )
    if not exists:
        db.add(GymMember(user_id=c.user_id, gym_id=c.gym_id, role=GymMemberRole.OWNER))
    c.status, c.reviewed_by, c.reviewed_at = ReviewStatus.APPROVED, user.id, _now()
    c.review_note = body.note if body else None
    audit(db, user, "claim.approve", "gym", c.gym_id, {"user_id": c.user_id})
    db.commit()


@router.post("/claims/{claim_id}/reject", status_code=204)
def reject_claim(
    claim_id: int,
    body: ReviewIn | None = None,
    user: User = Depends(admin),
    db: Session = Depends(get_db),
):
    c = _pending_claim(db, claim_id)
    c.status, c.reviewed_by, c.reviewed_at = ReviewStatus.REJECTED, user.id, _now()
    c.review_note = body.note if body else None
    audit(db, user, "claim.reject", "gym", c.gym_id, {"user_id": c.user_id})
    db.commit()


@router.delete("/gyms/{gym_id}/members/{user_id}", status_code=204)
def revoke_member(
    gym_id: int, user_id: str, user: User = Depends(admin), db: Session = Depends(get_db)
):
    m = db.scalar(select(GymMember).where(GymMember.gym_id == gym_id, GymMember.user_id == user_id))
    if not m:
        raise HTTPException(404, "Not found")
    db.delete(m)
    audit(db, user, "member.revoke", "gym", gym_id, {"user_id": user_id})
    db.commit()


# ---------- data sources (admin) ----------


class SourceOut(ApiModel):
    id: int
    gym_id: int
    gym_name: str | None = None
    kind: str
    url: str | None
    adapter: str | None
    config: dict | None
    notes: str | None
    usage_permitted: bool
    is_active: bool
    last_fetched_at: datetime | None
    last_success_at: datetime | None
    last_status: str | None
    last_report: dict | None


def _source_out(db: Session, s: DataSource) -> SourceOut:
    out = SourceOut.model_validate(s)
    gym = db.get(Gym, s.gym_id)
    out.gym_name = gym.name if gym else None
    return out


@router.get("/sources", response_model=list[SourceOut])
def list_sources(_: User = Depends(admin), db: Session = Depends(get_db)):
    return [_source_out(db, s) for s in db.scalars(select(DataSource).order_by(DataSource.id))]


@router.get("/source-adapters")
def source_adapters(_: User = Depends(admin)):
    """Code adapters and the data-defined parser formats an admin can choose from."""
    from typing import get_args

    from app.collectors.configured import ParserName

    return {"adapters": sorted(REGISTRY), "parsers": list(get_args(ParserName))}


def _check_config(config: dict | None) -> dict | None:
    if config is None:
        return None
    from pydantic import ValidationError

    from app.collectors.configured import SourceConfig

    try:
        return SourceConfig.model_validate(config).model_dump(exclude_none=True)
    except ValidationError as e:
        raise HTTPException(422, e.errors(include_url=False, include_context=False)) from e


def _kind(adapter: str | None, config: dict | None) -> str:
    from app.collectors.configured import KIND

    if adapter:
        return REGISTRY[adapter].kind
    return KIND[config["parser"]] if config else "manual"


class SourceIn(BaseModel):
    gym_id: int
    url: str | None = Field(None, max_length=1000, pattern=r"^https?://")
    adapter: str | None = None
    config: dict | None = None
    notes: str | None = Field(None, max_length=4000)


@router.post("/sources", response_model=SourceOut, status_code=201)
def create_source(body: SourceIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    if not db.get(Gym, body.gym_id):
        raise HTTPException(422, "Unknown gym")
    if body.adapter and body.adapter not in REGISTRY:
        raise HTTPException(422, "Unknown adapter")
    config = _check_config(body.config)
    # New sources are never permitted automatically: terms and robots.txt are reviewed
    # first and the outcome recorded in `notes`.
    s = DataSource(
        gym_id=body.gym_id,
        url=body.url,
        adapter=body.adapter,
        config=config,
        notes=body.notes,
        kind=_kind(body.adapter, config),
        usage_permitted=False,
    )
    db.add(s)
    db.flush()
    audit(db, user, "source.create", "source", s.id, body.model_dump(mode="json"))
    db.commit()
    return _source_out(db, s)


class SourcePatch(BaseModel):
    usage_permitted: bool | None = None
    is_active: bool | None = None
    url: str | None = Field(None, max_length=1000, pattern=r"^https?://")
    adapter: str | None = None
    config: dict | None = None
    notes: str | None = Field(None, max_length=4000)


@router.patch("/sources/{source_id}", response_model=SourceOut)
def update_source(
    source_id: int, body: SourcePatch, user: User = Depends(admin), db: Session = Depends(get_db)
):
    s = db.get(DataSource, source_id)
    if not s:
        raise HTTPException(404, "Not found")
    changes = body.model_dump(exclude_unset=True)
    if "adapter" in changes and changes["adapter"] and changes["adapter"] not in REGISTRY:
        raise HTTPException(422, "Unknown adapter")
    if "config" in changes:
        changes["config"] = _check_config(changes["config"])
    if changes.get("usage_permitted") and not (changes.get("notes") or s.notes):
        raise HTTPException(422, "Record the terms / robots.txt review in notes first")
    if {"url", "adapter", "config"} & changes.keys() and "usage_permitted" not in changes:
        changes["usage_permitted"] = False  # a different source needs a new review
    for k, v in changes.items():
        setattr(s, k, v)
    if {"adapter", "config"} & changes.keys():
        s.kind = _kind(s.adapter, s.config)
        s.last_hash = None
    audit(
        db,
        user,
        "source.update",
        "source",
        source_id,
        body.model_dump(mode="json", exclude_unset=True),
    )
    db.commit()
    return _source_out(db, s)


class PreviewIn(BaseModel):
    # Upload a saved copy (PDF, image, xlsx, csv, html) instead of fetching: lets an
    # admin build the config before the source is permitted.
    content_base64: str | None = Field(None, max_length=7_000_000)
    config: dict | None = None


@router.post("/sources/{source_id}/preview")
def preview_source(
    source_id: int,
    body: PreviewIn,
    _: User = Depends(admin),
    db: Session = Depends(get_db),
):
    import base64
    import binascii

    from app.collectors.base import adapter_for
    from app.collectors.configured import ConfiguredAdapter
    from app.collectors.pipeline import preview

    s = db.get(DataSource, source_id)
    if not s:
        raise HTTPException(404, "Not found")
    config = _check_config(body.config)
    adapter = ConfiguredAdapter(config) if config else adapter_for(s)
    if adapter is None:
        raise HTTPException(422, "Choose an adapter or a parser config")
    try:
        if body.content_base64:
            content = base64.b64decode(body.content_base64, validate=True)
        elif not s.usage_permitted:
            raise HTTPException(409, "Source not permitted yet: upload a saved copy to preview")
        elif not s.url:
            raise HTTPException(422, "Source has no URL")
        else:
            content = adapter.fetch(s.url)
        return preview(db, adapter, content)
    except HTTPException:
        raise
    except (binascii.Error, ValueError) as e:
        raise HTTPException(422, f"{type(e).__name__}: {e}") from e
    except Exception as e:  # noqa: BLE001 – parser/fetch failures are shown to the admin
        return {"parsed": 0, "valid": 0, "errors": [f"{type(e).__name__}: {e}"], "items": []}


@router.post("/sources/{source_id}/run")
def run_source_now(source_id: int, user: User = Depends(admin), db: Session = Depends(get_db)):
    """Manual trigger (normally Celery Beat)."""
    from app.collectors.base import adapter_for
    from app.collectors.pipeline import run_source

    s = db.get(DataSource, source_id)
    if not s:
        raise HTTPException(404, "Not found")
    adapter = adapter_for(s)
    if adapter is None:
        raise HTTPException(422, "Source has no adapter or parser config")
    audit(db, user, "source.run", "source", source_id)
    report = run_source(db, s, adapter)
    return report.__dict__


# ---------- users & audit (admin) ----------


class UserOut(ApiModel):
    id: str
    email: str | None
    display_name: str | None
    role: str
    created_at: datetime


@router.get("/users", response_model=list[UserOut])
def list_users(
    q: str | None = Query(None, max_length=100),
    _: User = Depends(admin),
    db: Session = Depends(get_db),
):
    stmt = select(User).order_by(User.created_at.desc()).limit(100)
    if q:
        stmt = stmt.where(User.email.ilike(f"%{q}%"))
    return db.scalars(stmt).all()


class RoleIn(BaseModel):
    role: UserRole


@router.patch("/users/{user_id}/role", response_model=UserOut)
def set_role(
    user_id: str, body: RoleIn, user: User = Depends(admin), db: Session = Depends(get_db)
):
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(404, "Not found")
    if target.id == user.id and body.role != UserRole.ADMIN:
        raise HTTPException(409, "You cannot demote yourself")
    audit(db, user, "user.role", "user", user_id, {"from": target.role, "to": body.role})
    target.role = body.role
    db.commit()
    return target


class AuditOut(ApiModel):
    id: int
    actor_id: str | None
    action: str
    entity_type: str
    entity_id: str
    data: dict
    created_at: datetime


@router.get("/audit-logs", response_model=list[AuditOut])
def audit_logs(
    action: str | None = Query(None, max_length=60),
    since: date | None = None,
    limit: int = Query(100, ge=1, le=500),
    _: User = Depends(admin),
    db: Session = Depends(get_db),
):
    stmt = select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if since:
        stmt = stmt.where(AuditLog.created_at >= datetime.combine(since, time(), tzinfo=BUDAPEST))
    return db.scalars(stmt).all()
