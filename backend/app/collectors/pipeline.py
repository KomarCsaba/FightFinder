"""fetch -> parse -> normalize -> validate -> diff -> apply, for one data source.

Runs inside a Celery worker in production (isolated network, no access to internal
services or production secrets); callable directly for tests and the CLI.
"""

from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.collectors.base import Adapter, NormalizedClass, RawClass
from app.collectors.change_detector import ExistingClass, content_hash, diff
from app.collectors.normalizer import (
    NormalizationError,
    detect_age_group,
    detect_level,
    detect_training_type,
    parse_day,
    parse_time_range,
    resolve_sport,
    strip_time_range,
)
from app.collectors.validator import validate
from app.core.enums import VerificationStatus
from app.core.timeutil import BUDAPEST
from app.modules.gyms.models import GymLocation
from app.modules.notifications.service import dispatch, notify_template_change, snapshot
from app.modules.quality.models import ChangeRequest, DataSource, SourceVersion
from app.modules.schedules.models import ClassTemplate
from app.modules.sports.models import Sport, SportAlias


@dataclass
class PipelineReport:
    source_id: int
    status: str = "ok"  # ok | unchanged | suspicious | refused | error
    parsed: int = 0
    valid: int = 0
    created: int = 0
    updated: int = 0
    queued_for_review: int = 0
    errors: list[str] = field(default_factory=list)


def normalize(
    raw: list[RawClass], aliases: dict[str, str], default_location: str | None
) -> tuple[list[NormalizedClass], list[str]]:
    out, errors = [], []
    for r in raw:
        try:
            weekday = parse_day(r.day)
            start, end = parse_time_range(r.time_range)
        except NormalizationError as e:
            errors.append(str(e))
            continue
        sport = resolve_sport(r.sport_hint or r.title, aliases)
        if not sport:
            errors.append(f"Unknown sport in {r.title!r}")
            continue
        text = " ".join(filter(None, [r.title, r.level_hint]))
        title = strip_time_range(r.title)  # grid cells contain the time too
        out.append(
            NormalizedClass(
                sport_slug=sport,
                title=title[:200],
                weekday=weekday,
                start_time=start,
                end_time=end,
                level=detect_level(text),
                age_group=detect_age_group(text),
                training_type=detect_training_type(text),
                coach_name=r.coach or None,
                location_slug=r.location_hint or default_location,
            )
        )
    return out, errors


def _template_to_normalized(t: ClassTemplate) -> NormalizedClass:
    return NormalizedClass(
        sport_slug=t.sport.slug,
        title=t.title,
        weekday=t.weekday,
        start_time=t.start_time,
        end_time=t.end_time,
        level=t.level,
        age_group=t.age_group,
        training_type=t.training_type,
        coach_name=t.coach_name,
        location_slug=t.location.slug,
    )


def run_source(
    db: Session, source: DataSource, adapter: Adapter, content: bytes | None = None
) -> PipelineReport:
    report = _run(db, source, adapter, content)
    source.last_status = report.status
    source.last_report = {**report.__dict__, "errors": report.errors[:50]}
    db.commit()
    if report.updated:
        dispatch(db)
    return report


def _run(
    db: Session, source: DataSource, adapter: Adapter, content: bytes | None
) -> PipelineReport:
    report = PipelineReport(source_id=source.id)
    now = datetime.now(BUDAPEST)
    if not source.usage_permitted:
        report.status = "refused"
        report.errors.append("Source use not yet reviewed/permitted")
        return report
    source.last_fetched_at = now
    try:
        if content is None:
            if not source.url:
                raise ValueError("source has no URL")
            content = adapter.fetch(source.url)
        raw = adapter.parse(content)
    except Exception as e:  # noqa: BLE001 – any adapter failure is reported, never raised
        report.status = "error"
        report.errors.append(f"{type(e).__name__}: {e}")
        db.commit()
        return report

    aliases = dict(
        db.execute(select(SportAlias.normalized, Sport.slug).join(SportAlias.sport)).all()
    )
    items, errors = normalize(raw, aliases, adapter.default_location_slug)
    valid, issues = validate(items)
    report.parsed, report.valid = len(raw), len(valid)
    report.errors += errors + [f"{i.message}: {i.item.title}" for i in issues]

    existing_rows = db.scalars(
        select(ClassTemplate)
        .options(joinedload(ClassTemplate.sport), joinedload(ClassTemplate.location))
        .where(ClassTemplate.source_id == source.id, ClassTemplate.is_active.is_(True))
    ).all()

    digest = content_hash(valid)
    if digest == source.last_hash:
        report.status = "unchanged"
        for t in existing_rows:
            t.last_verified_at = now
            if t.verification_status in (VerificationStatus.NEEDS_REFRESH,):
                t.verification_status = adapter.trust
        source.last_success_at = now
        db.commit()
        return report

    existing = [
        ExistingClass(t.id, _template_to_normalized(t), t.verification_status)
        for t in existing_rows
    ]
    by_id = {t.id: t for t in existing_rows}
    d = diff(existing, valid)
    if d.suspicious or (existing and not valid):
        report.status = "suspicious"
        report.errors.append(
            f"{len(d.missing)}/{len(existing)} classes vanished – "
            "parser probably broken; nothing applied"
        )
        db.commit()
        return report

    locations = {
        loc.slug: loc
        for loc in db.scalars(select(GymLocation).where(GymLocation.gym_id == source.gym_id))
    }
    sports = {s.slug: s.id for s in db.scalars(select(Sport))}

    for c in d.created:
        loc = locations.get(c.location_slug or "")
        if not loc:
            report.errors.append(f"Unknown location {c.location_slug!r} for {c.title}")
            continue
        db.add(
            ClassTemplate(
                location_id=loc.id,
                sport_id=sports[c.sport_slug],
                source_id=source.id,
                title=c.title,
                coach_name=c.coach_name,
                weekday=c.weekday,
                start_time=c.start_time,
                end_time=c.end_time,
                level=c.level,
                age_group=c.age_group,
                training_type=c.training_type,
                verification_status=adapter.trust,
                last_verified_at=now,
            )
        )
        report.created += 1

    for e, c in d.updated:
        t = by_id[e.id]
        if e.status == VerificationStatus.OWNER_CONFIRMED:
            db.add(
                ChangeRequest(
                    source_id=source.id,
                    gym_id=source.gym_id,
                    action="update",
                    class_template_id=t.id,
                    payload={
                        "end_time": c.end_time.isoformat(),
                        "title": c.title,
                        "level": c.level,
                        "training_type": c.training_type,
                        "coach_name": c.coach_name,
                    },
                    reason="Source differs from owner-confirmed data",
                )
            )
            report.queued_for_review += 1
            continue
        before = snapshot(t)
        t.end_time, t.title, t.level = c.end_time, c.title, c.level
        t.training_type, t.coach_name, t.age_group = c.training_type, c.coach_name, c.age_group
        t.verification_status, t.last_verified_at = adapter.trust, now
        notify_template_change(db, t, before)
        report.updated += 1

    for e in d.unchanged:
        t = by_id[e.id]
        t.last_verified_at = now
        if t.verification_status != VerificationStatus.OWNER_CONFIRMED:
            t.verification_status = adapter.trust

    for e in d.missing:
        t = by_id[e.id]
        db.add(
            ChangeRequest(
                source_id=source.id,
                gym_id=source.gym_id,
                action="deactivate",
                class_template_id=t.id,
                payload={},
                reason="Class no longer listed in source",
            )
        )
        if t.verification_status != VerificationStatus.OWNER_CONFIRMED:
            t.verification_status = VerificationStatus.UNCERTAIN
        report.queued_for_review += 1

    db.add(
        SourceVersion(
            source_id=source.id,
            content_hash=digest,
            parsed=[
                {
                    **c.__dict__,
                    "start_time": c.start_time.isoformat(),
                    "end_time": c.end_time.isoformat(),
                }
                for c in valid
            ],
        )
    )
    source.last_hash, source.last_success_at = digest, now
    db.commit()
    return report


def preview(db: Session, adapter: Adapter, content: bytes) -> dict:
    """Dry run for the admin UI: parse + normalize + validate, change nothing."""
    raw = adapter.parse(content)
    aliases = dict(
        db.execute(select(SportAlias.normalized, Sport.slug).join(SportAlias.sport)).all()
    )
    items, errors = normalize(raw, aliases, adapter.default_location_slug)
    valid, issues = validate(items)
    return {
        "parsed": len(raw),
        "valid": len(valid),
        "trust": adapter.trust,
        "errors": (errors + [f"{i.message}: {i.item.title}" for i in issues])[:100],
        "items": [
            {
                **c.__dict__,
                "start_time": c.start_time.strftime("%H:%M"),
                "end_time": c.end_time.strftime("%H:%M"),
            }
            for c in valid[:300]
        ],
    }
