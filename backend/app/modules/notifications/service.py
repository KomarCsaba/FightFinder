"""Who gets told what when the schedule changes, and delivery of the outbox.

Notifications are written in the same transaction as the change that caused them
(outbox pattern); `dispatch()` after commit hands delivery to Celery, or delivers
in-process when no broker is configured (development, tests).
"""

import hashlib
import json
import logging
from collections.abc import Iterable
from datetime import date, datetime, time, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.timeutil import BUDAPEST
from app.modules.auth.models import GymMember, User
from app.modules.gyms.models import Gym, GymLocation
from app.modules.notifications import webpush
from app.modules.notifications.email import EmailMessage, get_email_backend
from app.modules.notifications.models import (
    Notification,
    NotificationSettings,
    PushSubscription,
)
from app.modules.planner.models import TrainingPlan, TrainingPlanItem
from app.modules.schedules.models import ClassTemplate

log = logging.getLogger("fightfinder.notifications")

WEEKDAYS = {
    "hu": ["hétfő", "kedd", "szerda", "csütörtök", "péntek", "szombat", "vasárnap"],
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
}

TEXTS = {
    "class_cancelled": {
        "hu": ("Elmarad: {title}", "{gym} – {date} {start} órakor az edzés elmarad.{reason}"),
        "en": ("Cancelled: {title}", "{gym} – the {start} class on {date} is cancelled.{reason}"),
    },
    "class_modified": {
        "hu": ("Változás: {title}", "{gym} – {date}: {details}{reason}"),
        "en": ("Changed: {title}", "{gym} – {date}: {details}{reason}"),
    },
    "class_changed": {
        "hu": ("Órarendváltozás: {title}", "{gym} – mostantól: {details}"),
        "en": ("Timetable change: {title}", "{gym} – from now on: {details}"),
    },
    "class_removed": {
        "hu": (
            "Megszűnt: {title}",
            "{gym} – a {weekday} {start} órás edzés kikerült az órarendből.",
        ),
        "en": ("Discontinued: {title}", "{gym} – the {weekday} {start} class is no longer held."),
    },
    "location_closed": {
        "hu": ("Zárva: {gym}", "{location} zárva lesz: {period}.{reason}"),
        "en": ("Closed: {gym}", "{location} is closed {period}.{reason}"),
    },
    "owner_reminder": {
        "hu": (
            "Erősítsd meg az órarendet: {gym}",
            "{count} órát rég nem ellenőriztek. "
            "Egy kattintással megerősítheted, hogy még érvényesek.",
        ),
        "en": (
            "Please confirm your timetable: {gym}",
            "{count} classes haven't been checked "
            "recently. Confirm in one click that they are still correct.",
        ),
    },
}


def _lang(user: User) -> str:
    return "en" if (user.locale or "hu").startswith("en") else "hu"


def _hm(t: time | None) -> str:
    return t.strftime("%H:%M") if t else ""


def _date(d: date, lang: str) -> str:
    wd = WEEKDAYS[lang][d.weekday()]
    return f"{d:%Y.%m.%d.} ({wd})" if lang == "hu" else f"{wd}, {d:%d %b %Y}"


def _reason(reason: str | None, lang: str) -> str:
    if not reason:
        return ""
    return f" {'Ok' if lang == 'hu' else 'Reason'}: {reason}"


def _gym_url(gym: Gym, lang: str) -> str:
    return f"{get_settings().public_web_url.rstrip('/')}/{lang}/gyms/{gym.slug}"


def _settings(db: Session, user_id: str) -> NotificationSettings:
    s = db.get(NotificationSettings, user_id)
    return s or NotificationSettings(
        user_id=user_id, email_enabled=True, push_enabled=True, owner_reminders=True
    )


def _add(
    db: Session,
    user: User,
    kind: str,
    fmt: dict,
    url: str | None,
    data: dict,
    scope: str,
) -> Notification | None:
    lang = _lang(user)
    title_t, body_t = TEXTS[kind][lang]
    title, body = title_t.format(**fmt), body_t.format(**fmt)
    digest = hashlib.sha1(f"{title}\n{body}".encode()).hexdigest()[:12]
    key = f"{kind}:{scope}:{digest}"
    exists = db.scalar(
        select(Notification.id).where(
            Notification.user_id == user.id, Notification.dedupe_key == key
        )
    )
    if exists:
        return None
    n = Notification(
        user_id=user.id,
        kind=kind,
        title=title[:200],
        body=body,
        url=url,
        data=data,
        dedupe_key=key,
        delivery_log={},
    )
    db.add(n)
    return n


def subscribers(db: Session, template_ids: Iterable[int], exclude: str | None = None):
    """(user, template) pairs: everyone who saved one of these classes in a plan."""
    ids = list(set(template_ids))
    if not ids:
        return []
    rows = db.execute(
        select(User, TrainingPlanItem.class_template_id)
        .join(TrainingPlan, TrainingPlan.user_id == User.id)
        .join(TrainingPlanItem, TrainingPlanItem.plan_id == TrainingPlan.id)
        .where(TrainingPlanItem.class_template_id.in_(ids))
    ).all()
    seen, out = set(), []
    for user, tid in rows:
        if user.id == exclude or (user.id, tid) in seen:
            continue
        seen.add((user.id, tid))
        out.append((user, tid))
    return out


def _templates(db: Session, ids: Iterable[int]) -> dict[int, ClassTemplate]:
    rows = db.scalars(
        select(ClassTemplate)
        .options(joinedload(ClassTemplate.location).joinedload(GymLocation.gym))
        .where(ClassTemplate.id.in_(list(set(ids))))
    ).unique()
    return {t.id: t for t in rows}


def _base_fmt(t: ClassTemplate, lang: str) -> dict:
    return {
        "title": t.title,
        "gym": t.location.gym.name,
        "start": _hm(t.start_time),
        "weekday": WEEKDAYS[lang][t.weekday],
    }


def notify_exception(
    db: Session,
    t: ClassTemplate,
    on: date,
    kind: str,
    reason: str | None = None,
    new_start: time | None = None,
    new_end: time | None = None,
    new_coach: str | None = None,
    actor_id: str | None = None,
) -> int:
    """One-off cancellation or change on a specific date."""
    count = 0
    for user, _ in subscribers(db, [t.id], exclude=actor_id):
        lang = _lang(user)
        details = []
        if new_start or new_end:
            details.append(
                f"{_hm(new_start or t.start_time)}–{_hm(new_end or t.end_time)}"
                + (" (eredetileg " if lang == "hu" else " (was ")
                + f"{_hm(t.start_time)}–{_hm(t.end_time)})"
            )
        if new_coach:
            details.append(("edző: " if lang == "hu" else "coach: ") + new_coach)
        fmt = {
            **_base_fmt(t, lang),
            "date": _date(on, lang),
            "reason": _reason(reason, lang),
            "details": ", ".join(details) or ("módosult" if lang == "hu" else "modified"),
        }
        n = _add(
            db,
            user,
            f"class_{kind}",
            fmt,
            _gym_url(t.location.gym, lang),
            {"class_id": t.id, "date": on.isoformat()},
            f"{t.id}:{on.isoformat()}",
        )
        count += n is not None
    return count


CHANGE_FIELDS = ("weekday", "start_time", "end_time", "coach_name", "location_id", "title")


def snapshot(t: ClassTemplate) -> dict:
    return {f: getattr(t, f) for f in CHANGE_FIELDS}


def notify_template_change(
    db: Session, t: ClassTemplate, before: dict, actor_id: str | None = None
) -> int:
    """Recurring change (new time, day, coach or location) of a saved class."""
    after = snapshot(t)
    if before == after:
        return 0
    if not t.is_active:
        return notify_removed(db, [t.id], actor_id)
    db.refresh(t, ["location"])
    count = 0
    for user, _ in subscribers(db, [t.id], exclude=actor_id):
        lang = _lang(user)
        details = [f"{WEEKDAYS[lang][t.weekday]} {_hm(t.start_time)}–{_hm(t.end_time)}"]
        if before["coach_name"] != after["coach_name"] and t.coach_name:
            details.append(("edző: " if lang == "hu" else "coach: ") + t.coach_name)
        if before["location_id"] != after["location_id"]:
            details.append(t.location.address)
        fmt = {**_base_fmt(t, lang), "details": ", ".join(details)}
        n = _add(
            db,
            user,
            "class_changed",
            fmt,
            _gym_url(t.location.gym, lang),
            {"class_id": t.id},
            str(t.id),
        )
        count += n is not None
    return count


def notify_removed(db: Session, template_ids: Iterable[int], actor_id: str | None = None) -> int:
    templates = _templates(db, template_ids)
    count = 0
    for user, tid in subscribers(db, templates, exclude=actor_id):
        t, lang = templates[tid], _lang(user)
        n = _add(
            db,
            user,
            "class_removed",
            _base_fmt(t, lang),
            _gym_url(t.location.gym, lang),
            {"class_id": t.id},
            str(t.id),
        )
        count += n is not None
    return count


def notify_closure(
    db: Session,
    location: GymLocation,
    start: date,
    end: date,
    reason: str | None,
    actor_id: str | None = None,
) -> int:
    ids = db.scalars(
        select(ClassTemplate.id).where(
            ClassTemplate.location_id == location.id, ClassTemplate.is_active.is_(True)
        )
    ).all()
    gym = db.get(Gym, location.gym_id)
    users = {u.id: u for u, _ in subscribers(db, ids, exclude=actor_id)}
    count = 0
    for user in users.values():
        lang = _lang(user)
        period = (
            _date(start, lang) if start == end else f"{_date(start, lang)} – {_date(end, lang)}"
        )
        fmt = {
            "gym": gym.name,
            "location": location.name or gym.name,
            "period": period,
            "reason": _reason(reason, lang),
        }
        n = _add(
            db,
            user,
            "location_closed",
            fmt,
            _gym_url(gym, lang),
            {"location_id": location.id, "start": start.isoformat(), "end": end.isoformat()},
            f"{location.id}:{start.isoformat()}:{end.isoformat()}",
        )
        count += n is not None
    return count


def owner_reminders(db: Session, today: date | None = None) -> int:
    """Weekly: ask gym owners to re-confirm classes that are going stale."""
    from sqlalchemy import func

    from app.core.enums import VerificationStatus

    today = today or datetime.now(BUDAPEST).date()
    week = today.isocalendar()
    rows = db.execute(
        select(GymLocation.gym_id, func.count(ClassTemplate.id))
        .join(ClassTemplate.location)
        .where(
            ClassTemplate.is_active.is_(True),
            ClassTemplate.verification_status.in_(
                [VerificationStatus.NEEDS_REFRESH, VerificationStatus.UNCERTAIN]
            ),
        )
        .group_by(GymLocation.gym_id)
    ).all()
    count = 0
    for gym_id, n_classes in rows:
        gym = db.get(Gym, gym_id)
        members = db.scalars(
            select(User)
            .join(GymMember, GymMember.user_id == User.id)
            .where(GymMember.gym_id == gym_id)
        ).all()
        for user in members:
            if not _settings(db, user.id).owner_reminders:
                continue
            lang = _lang(user)
            url = f"{get_settings().public_web_url.rstrip('/')}/{lang}/owner/{gym_id}"
            n = _add(
                db,
                user,
                "owner_reminder",
                {"gym": gym.name, "count": n_classes},
                url,
                {"gym_id": gym_id},
                f"{gym_id}:{week.year}-W{week.week}",
            )
            count += n is not None
    db.commit()
    return count


# ---------- delivery ----------


def _vapid() -> webpush.Vapid | None:
    s = get_settings()
    if not s.vapid_private_key:
        return None
    return webpush.Vapid.from_b64(s.vapid_private_key, s.vapid_subject or s.public_web_url)


def _email_text(n: Notification, lang: str) -> str:
    footer = (
        "Az értesítéseket a fiókodban kapcsolhatod ki."
        if lang == "hu"
        else "You can turn notifications off in your account."
    )
    return f"{n.body}\n\n{n.url or ''}\n\n—\nFightFinder · {footer}\n"


def deliver_pending(db: Session, limit: int = 200) -> int:
    pending = db.scalars(
        select(Notification)
        .where(Notification.delivered_at.is_(None))
        .order_by(Notification.id)
        .limit(limit)
    ).all()
    if not pending:
        return 0
    mailer = get_email_backend()
    vapid = _vapid()
    now = datetime.now(BUDAPEST)
    for n in pending:
        user = db.get(User, n.user_id)
        prefs = _settings(db, n.user_id)
        result: dict = {}
        if prefs.email_enabled and user and user.email:
            try:
                mailer.send(
                    EmailMessage(
                        to=user.email,
                        subject=f"FightFinder: {n.title}",
                        text=_email_text(n, _lang(user)),
                    )
                )
                result["email"] = "sent"
            except Exception as e:  # noqa: BLE001
                log.warning("email failed for notification %s: %s", n.id, e)
                result["email"] = f"error: {type(e).__name__}"
        if prefs.push_enabled and vapid:
            payload = json.dumps(
                {"title": n.title, "body": n.body, "url": n.url, "tag": n.dedupe_key}
            ).encode()
            subs = db.scalars(
                select(PushSubscription).where(PushSubscription.user_id == n.user_id)
            ).all()
            sent = 0
            for sub in subs:
                try:
                    webpush.send(vapid, sub.endpoint, sub.p256dh, sub.auth, payload)
                    sent += 1
                except webpush.PushGone:
                    db.delete(sub)
                except Exception as e:  # noqa: BLE001
                    sub.last_error = f"{type(e).__name__}: {e}"[:300]
            if subs:
                result["push"] = sent
        n.delivery_log = result
        n.delivered_at = now
    db.commit()
    return len(pending)


def dispatch(db: Session) -> None:
    """Call after committing a change that may have created notifications."""
    if get_settings().redis_url:
        from app.worker import deliver_notifications

        try:
            deliver_notifications.delay()
            return
        except Exception as e:  # noqa: BLE001 – broker down: the beat job retries later
            log.warning("could not enqueue delivery: %s", e)
            return
    try:
        deliver_pending(db)
    except Exception:  # noqa: BLE001 – never fail the user's request over delivery
        log.exception("in-process notification delivery failed")
        db.rollback()


def purge_old(db: Session, days: int = 180) -> int:
    cutoff = datetime.now(BUDAPEST) - timedelta(days=days)
    res = db.execute(delete(Notification).where(Notification.created_at < cutoff))
    db.commit()
    return res.rowcount or 0
