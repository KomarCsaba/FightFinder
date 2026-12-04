from datetime import date, datetime, time
from decimal import Decimal
from typing import Literal

from app.core.enums import AgeGroup, SkillLevel, TrainingType, TrialOption, VerificationStatus
from app.core.schemas import ApiModel
from app.modules.geography.router import DistrictOut
from app.modules.sports.schemas import SportRef


class GymRef(ApiModel):
    slug: str
    name: str


class LocationRef(ApiModel):
    slug: str
    name: str
    address: str
    latitude: float
    longitude: float
    district: DistrictOut | None


class TravelOut(ApiModel):
    minutes: int
    distance_km: float
    mode: Literal["walk", "transit"]
    provider: Literal["heuristic", "otp"]


class ClassInfo(ApiModel):
    template_id: int
    title: str
    sport: SportRef
    gym: GymRef
    location: LocationRef
    level: SkillLevel
    age_group: AgeGroup
    training_type: TrainingType
    languages: list[str]
    trial: TrialOption
    booking_required: bool
    capacity: int | None
    coach_name: str | None
    verification_status: VerificationStatus
    last_verified_at: datetime | None


class OccurrenceOut(ClassInfo):
    date: date
    start_time: time
    end_time: time
    status: Literal["scheduled", "modified", "cancelled"]
    note: str | None
    original_start_time: time | None
    travel: TravelOut | None
    drop_in_price_huf: Decimal | None


class SearchResponse(ApiModel):
    total: int
    items: list[OccurrenceOut]


class ClassDetail(ClassInfo):
    weekday: int
    start_time: time
    end_time: time
    valid_from: date | None
    valid_until: date | None
    notes: str | None
    upcoming: list[OccurrenceOut]


class WeeklySlot(ClassInfo):
    weekday: int
    start_time: time
    end_time: time


class WeeklyDay(ApiModel):
    weekday: int
    date: date
    items: list[OccurrenceOut]


class WeeklyResponse(ApiModel):
    week_start: date
    days: list[WeeklyDay]
