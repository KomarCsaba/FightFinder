"""Collector contracts.

Each data source gets its own small adapter (fetch + parse). Shared logic –
normalization, validation, change detection – lives in separate modules so no
adapter ever mixes in another gym's quirks.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import time

from app.core.enums import AgeGroup, SkillLevel, SourceKind, TrainingType, VerificationStatus


@dataclass
class RawClass:
    """What a parser extracted, still as text."""

    day: str
    time_range: str
    title: str
    sport_hint: str | None = None
    level_hint: str | None = None
    coach: str | None = None
    location_hint: str | None = None
    extra: dict = field(default_factory=dict)


@dataclass(frozen=True)
class NormalizedClass:
    sport_slug: str
    title: str
    weekday: int
    start_time: time
    end_time: time
    level: SkillLevel = SkillLevel.ALL
    age_group: AgeGroup = AgeGroup.ADULT
    training_type: TrainingType = TrainingType.MIXED
    coach_name: str | None = None
    location_slug: str | None = None

    @property
    def key(self) -> tuple:
        """Identity used for change detection: one class per location/day/start/sport."""
        return (self.location_slug, self.weekday, self.start_time, self.sport_slug)


class Adapter(ABC):
    """One per data source. `fetch` returns raw bytes; `parse` is pure and is tested
    against saved fixtures in data/fixtures."""

    key: str
    kind: SourceKind
    default_location_slug: str | None = None
    # Status given to classes this adapter creates or confirms (OCR -> uncertain).
    trust: VerificationStatus = VerificationStatus.SOURCE_VERIFIED

    @abstractmethod
    def parse(self, content: bytes) -> list[RawClass]: ...

    def fetch(self, url: str) -> bytes:
        from app.collectors.fetcher import SafeFetcher

        return SafeFetcher().get(url)


REGISTRY: dict[str, type[Adapter]] = {}


def register(cls: type[Adapter]) -> type[Adapter]:
    REGISTRY[cls.key] = cls
    return cls


def adapter_for(source) -> Adapter | None:
    """Code adapter registered under `source.adapter`, else one built from `source.config`."""
    import app.collectors.adapters  # noqa: F401  (registers code adapters)

    if source.adapter and source.adapter in REGISTRY:
        return REGISTRY[source.adapter]()
    if getattr(source, "config", None):
        from app.collectors.configured import ConfiguredAdapter

        return ConfiguredAdapter(source.config)
    return None
