from datetime import datetime, timedelta

from sqlalchemy import or_, update
from sqlalchemy.orm import Session

from app.core.enums import VerificationStatus
from app.core.timeutil import BUDAPEST
from app.modules.schedules.models import ClassTemplate

SOURCE_MAX_AGE = timedelta(days=21)
OWNER_MAX_AGE = timedelta(days=90)


def mark_stale(db: Session, now: datetime | None = None) -> int:
    """Nightly job (Celery Beat): data nobody re-confirmed recently -> needs_refresh."""
    now = now or datetime.now(BUDAPEST)
    res = db.execute(
        update(ClassTemplate)
        .where(
            ClassTemplate.is_active.is_(True),
            or_(
                ClassTemplate.last_verified_at.is_(None),
                (ClassTemplate.verification_status == VerificationStatus.SOURCE_VERIFIED)
                & (ClassTemplate.last_verified_at < now - SOURCE_MAX_AGE),
                (ClassTemplate.verification_status == VerificationStatus.OWNER_CONFIRMED)
                & (ClassTemplate.last_verified_at < now - OWNER_MAX_AGE),
            ),
            ClassTemplate.verification_status.in_(
                [VerificationStatus.SOURCE_VERIFIED, VerificationStatus.OWNER_CONFIRMED]
            ),
        )
        .values(verification_status=VerificationStatus.NEEDS_REFRESH)
    )
    db.commit()
    return res.rowcount or 0
