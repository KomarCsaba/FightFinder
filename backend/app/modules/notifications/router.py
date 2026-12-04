from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.schemas import ApiModel
from app.core.timeutil import BUDAPEST
from app.database.session import get_db
from app.modules.auth.deps import current_user
from app.modules.auth.models import User
from app.modules.notifications.models import (
    Notification,
    NotificationSettings,
    PushSubscription,
)
from app.modules.notifications.service import _settings, _vapid

router = APIRouter(tags=["notifications"])


class NotificationOut(ApiModel):
    id: int
    kind: str
    title: str
    body: str
    url: str | None
    created_at: datetime
    read_at: datetime | None


class NotificationList(BaseModel):
    unread: int
    items: list[NotificationOut]


@router.get("/me/notifications", response_model=NotificationList)
def list_notifications(
    limit: int = Query(30, ge=1, le=100),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    items = db.scalars(
        select(Notification)
        .where(Notification.user_id == user.id)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .limit(limit)
    ).all()
    unread = db.scalar(
        select(func.count()).where(Notification.user_id == user.id, Notification.read_at.is_(None))
    )
    return NotificationList(unread=unread or 0, items=items)


@router.post("/me/notifications/{notification_id}/read", status_code=204)
def mark_read(
    notification_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    n = db.get(Notification, notification_id)
    if not n or n.user_id != user.id:
        raise HTTPException(404, "Not found")
    n.read_at = n.read_at or datetime.now(BUDAPEST)
    db.commit()


@router.post("/me/notifications/read-all", status_code=204)
def mark_all_read(user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
        .values(read_at=datetime.now(BUDAPEST))
    )
    db.commit()


class SettingsOut(ApiModel):
    email_enabled: bool
    push_enabled: bool
    owner_reminders: bool
    push_available: bool = False
    push_devices: int = 0


class SettingsIn(BaseModel):
    email_enabled: bool | None = None
    push_enabled: bool | None = None
    owner_reminders: bool | None = None


def _settings_out(db: Session, user: User) -> SettingsOut:
    s = _settings(db, user.id)
    devices = db.scalar(select(func.count()).where(PushSubscription.user_id == user.id))
    return SettingsOut(
        email_enabled=s.email_enabled,
        push_enabled=s.push_enabled,
        owner_reminders=s.owner_reminders,
        push_available=_vapid() is not None,
        push_devices=devices or 0,
    )


@router.get("/me/notification-settings", response_model=SettingsOut)
def get_settings_(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _settings_out(db, user)


@router.put("/me/notification-settings", response_model=SettingsOut)
def put_settings(
    body: SettingsIn, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    s = db.get(NotificationSettings, user.id)
    if s is None:
        s = NotificationSettings(user_id=user.id)
        db.add(s)
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(s, k, v)
    db.commit()
    return _settings_out(db, user)


@router.get("/push/public-key")
def push_public_key():
    v = _vapid()
    if v is None:
        raise HTTPException(404, "Web Push is not configured")
    return {"public_key": v.public_key_b64}


class SubscriptionKeys(BaseModel):
    p256dh: str = Field(max_length=200)
    auth: str = Field(max_length=100)


class SubscriptionIn(BaseModel):
    endpoint: str = Field(max_length=1000, pattern=r"^https://")
    keys: SubscriptionKeys


@router.post("/me/push-subscriptions", status_code=204)
def subscribe(
    body: SubscriptionIn,
    request: Request,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    sub = db.scalar(select(PushSubscription).where(PushSubscription.endpoint == body.endpoint))
    if sub is None:
        sub = PushSubscription(endpoint=body.endpoint)
        db.add(sub)
    sub.user_id = user.id
    sub.p256dh, sub.auth = body.keys.p256dh, body.keys.auth
    sub.user_agent = (request.headers.get("user-agent") or "")[:300]
    sub.last_error = None
    db.commit()


class Unsubscribe(BaseModel):
    endpoint: str


@router.post("/me/push-subscriptions/remove", status_code=204)
def unsubscribe(
    body: Unsubscribe, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    sub = db.scalar(
        select(PushSubscription).where(
            PushSubscription.endpoint == body.endpoint, PushSubscription.user_id == user.id
        )
    )
    if sub:
        db.delete(sub)
        db.commit()
