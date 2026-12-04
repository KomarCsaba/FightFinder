"""Decide what a fresh scrape means for the live schedule.

Rules (docs/architecture/data-quality.md):
  * identical content hash -> nothing to do, only bump last-checked timestamps
  * a scrape that suddenly loses most classes is treated as a broken scraper, not as
    mass cancellation: nothing is applied, an alert is raised
  * new classes are created directly as `source_verified`
  * changes to existing classes are applied directly, unless the existing row is
    `owner_confirmed` -> a ChangeRequest is queued for moderation
  * classes missing from the source are never deleted automatically: a 'deactivate'
    ChangeRequest is queued and the class is marked `uncertain`
"""

import hashlib
import json
from dataclasses import dataclass, field

from app.collectors.base import NormalizedClass
from app.core.enums import VerificationStatus

SUSPICIOUS_DROP_RATIO = 0.5


def content_hash(items: list[NormalizedClass]) -> str:
    payload = sorted(
        json.dumps(
            [
                c.location_slug,
                c.weekday,
                c.start_time.isoformat(),
                c.end_time.isoformat(),
                c.sport_slug,
                c.title,
                c.level,
                c.training_type,
                c.coach_name,
            ],
            ensure_ascii=False,
        )
        for c in items
    )
    return hashlib.sha256("\n".join(payload).encode()).hexdigest()


@dataclass(frozen=True)
class ExistingClass:
    id: int
    data: NormalizedClass
    status: VerificationStatus


@dataclass
class Diff:
    created: list[NormalizedClass] = field(default_factory=list)
    updated: list[tuple[ExistingClass, NormalizedClass]] = field(default_factory=list)
    unchanged: list[ExistingClass] = field(default_factory=list)
    missing: list[ExistingClass] = field(default_factory=list)
    suspicious: bool = False

    @property
    def has_changes(self) -> bool:
        return bool(self.created or self.updated or self.missing)


def _same(a: NormalizedClass, b: NormalizedClass) -> bool:
    return (a.end_time, a.title, a.level, a.training_type, a.coach_name, a.age_group) == (
        b.end_time,
        b.title,
        b.level,
        b.training_type,
        b.coach_name,
        b.age_group,
    )


def diff(existing: list[ExistingClass], fresh: list[NormalizedClass]) -> Diff:
    d = Diff()
    by_key = {e.data.key: e for e in existing}
    fresh_keys = set()
    for c in fresh:
        fresh_keys.add(c.key)
        e = by_key.get(c.key)
        if e is None:
            d.created.append(c)
        elif _same(e.data, c):
            d.unchanged.append(e)
        else:
            d.updated.append((e, c))
    d.missing = [e for k, e in by_key.items() if k not in fresh_keys]
    if existing and len(d.missing) > len(existing) * SUSPICIOUS_DROP_RATIO:
        d.suspicious = True
    return d
