from datetime import datetime, time
from decimal import Decimal

from app.core.enums import PlanKind, SkillLevel, TrainingType, VerificationStatus
from app.core.schemas import ApiModel
from app.modules.geography.router import DistrictOut
from app.modules.sports.schemas import SportRef


class LocationOut(ApiModel):
    id: int
    slug: str
    name: str
    address: str
    postal_code: str | None
    district: DistrictOut | None
    latitude: float
    longitude: float
    facilities: list[str]
    amenities: list[str]
    gear_rental: bool
    accepted_passes: list[str]
    last_verified_at: datetime | None


class GymSummary(ApiModel):
    id: int
    slug: str
    name: str
    website: str | None
    logo_url: str | None
    locations: list[LocationOut]
    sports: list[SportRef]


class PlanOut(ApiModel):
    id: int
    name: str
    kind: PlanKind
    price_huf: Decimal
    sessions: int | None
    validity_days: int | None
    is_student: bool
    sport_slugs: list[str]


class WeeklyClassOut(ApiModel):
    id: int
    title: str
    sport: SportRef
    location_slug: str
    weekday: int
    start_time: time
    end_time: time
    level: SkillLevel
    training_type: TrainingType
    languages: list[str]
    coach_name: str | None
    verification_status: VerificationStatus


class GymDetail(GymSummary):
    description_hu: str | None
    description_en: str | None
    email: str | None
    phone: str | None
    instagram: str | None
    facebook: str | None
    has_competition_team: bool
    plans: list[PlanOut]
    classes: list[WeeklyClassOut]
    sources: list[str]


class MapPoint(ApiModel):
    location_id: int
    gym_slug: str
    gym_name: str
    location_name: str
    address: str
    latitude: float
    longitude: float
    sports: list[SportRef]
