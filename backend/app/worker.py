"""Celery worker and beat schedule.

    celery -A app.worker worker -Q default,collect --loglevel=info
    celery -A app.worker beat --loglevel=info

Collector tasks go to their own `collect` queue so they can run in an isolated
container (no internal network, no production secrets beyond the database role).
"""

import logging
from datetime import datetime, timedelta

from celery import Celery
from celery.schedules import crontab
from sqlalchemy import or_, select

from app.core.config import get_settings
from app.core.timeutil import BUDAPEST
from app.database.session import SessionLocal

log = logging.getLogger("fightfinder.worker")
settings = get_settings()

celery = Celery("fightfinder", broker=settings.redis_url or "memory://")
celery.conf.update(
    timezone=settings.timezone,
    task_default_queue="default",
    task_routes={"collect.*": {"queue": "collect"}},
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_ignore_result=True,
    beat_schedule={
        "deliver-notifications": {"task": "notifications.deliver", "schedule": 60.0},
        "mark-stale": {"task": "quality.mark_stale", "schedule": crontab(hour=3, minute=15)},
        "collect-due": {"task": "collect.due_sources", "schedule": crontab(hour=4, minute=5)},
        "owner-reminders": {
            "task": "notifications.owner_reminders",
            "schedule": crontab(day_of_week=1, hour=9, minute=7),
        },
        "purge-notifications": {
            "task": "notifications.purge",
            "schedule": crontab(day_of_month=1, hour=2, minute=40),
        },
    },
)


@celery.task(name="notifications.deliver")
def deliver_notifications() -> int:
    from app.modules.notifications.service import deliver_pending

    with SessionLocal() as db:
        return deliver_pending(db)


@celery.task(name="notifications.owner_reminders")
def owner_reminders() -> int:
    from app.modules.notifications.service import dispatch, owner_reminders

    with SessionLocal() as db:
        n = owner_reminders(db)
        dispatch(db)
        return n


@celery.task(name="notifications.purge")
def purge_notifications() -> int:
    from app.modules.notifications.service import purge_old

    with SessionLocal() as db:
        return purge_old(db)


@celery.task(name="quality.mark_stale")
def mark_stale() -> int:
    from app.modules.quality.service import mark_stale as run

    with SessionLocal() as db:
        return run(db)


def due_source_ids(db, now: datetime | None = None, min_age: timedelta = timedelta(hours=20)):
    from app.modules.quality.models import DataSource

    now = now or datetime.now(BUDAPEST)
    return db.scalars(
        select(DataSource.id).where(
            DataSource.is_active.is_(True),
            DataSource.usage_permitted.is_(True),
            or_(DataSource.adapter.is_not(None), DataSource.config.is_not(None)),
            DataSource.url.is_not(None),
            or_(DataSource.last_fetched_at.is_(None), DataSource.last_fetched_at < now - min_age),
        )
    ).all()


@celery.task(name="collect.due_sources")
def collect_due_sources() -> int:
    with SessionLocal() as db:
        ids = due_source_ids(db)
    for sid in ids:
        collect_source.delay(sid)
    return len(ids)


@celery.task(name="collect.source", rate_limit="6/m")
def collect_source(source_id: int) -> dict:
    from app.collectors.base import adapter_for
    from app.collectors.pipeline import run_source
    from app.modules.quality.models import DataSource

    with SessionLocal() as db:
        source = db.get(DataSource, source_id)
        adapter = adapter_for(source) if source else None
        if adapter is None:
            return {"status": "skipped"}
        report = run_source(db, source, adapter)
        log.info("source %s: %s", source_id, report.status)
        return {"status": report.status}
