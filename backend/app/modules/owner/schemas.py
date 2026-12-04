from datetime import date, datetime, time
from decimal import Decimal

from pydantic import BaseModel, Field, model_validator

from app.core.enums import (
    AgeGroup,
    ExceptionKind,
    PlanKind,
    SkillLevel,
    TrainingType,
    TrialOption,
    VerificationStatus,
)
from app.core.schemas import ApiModel
from app.modules.gyms.schemas import LocationOut, PlanOut

LANG = r"^[a-z]{2}$"


class ClassFields(BaseModel):
    location_id: int | None = None
    sport_slug: str | None = Field(None, max_length=60)
    title: str | None = Field(None, min_length=1, max_length=200)
    coach_name: str | None = Field(None, max_length=200)
    weekday: int | None = Field(None, ge=0, le=6)
    start_time: time | None = None
    end_time: time | None = None
    interval_weeks: int | None = Field(None, ge=1, le=4)
    valid_from: date | None = None
    valid_until: date | None = None
    level: SkillLevel | None = None
    age_group: AgeGroup | None = None
    training_type: TrainingType | None = None
    languages: list[str] | None = Field(None, max_length=5)
    booking_required: bool | None = None
    trial: TrialOption | None = None
    capacity: int | None = Field(None, ge=1, le=500)
    notes: str | None = Field(None, max_length=2000)

    @model_validator(mode="after")
    def _check(self):
        import re

        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time")
        if self.valid_from and self.valid_until and self.valid_until < self.valid_from:
            raise ValueError("valid_until must not be before valid_from")
        if self.languages and not all(re.match(LANG, x) for x in self.languages):
            raise ValueError("languages must be ISO 639-1 codes")
        return self


class ClassCreate(ClassFields):
    location_id: int
    sport_slug: str = Field(max_length=60)
    title: str = Field(min_length=1, max_length=200)
    weekday: int = Field(ge=0, le=6)
    start_time: time
    end_time: time


class ClassPatch(ClassFields):
    pass


class OwnerClassOut(ApiModel):
    id: int
    location_id: int
    sport_slug: str
    title: str
    coach_name: str | None
    weekday: int
    start_time: time
    end_time: time
    interval_weeks: int
    valid_from: date | None
    valid_until: date | None
    level: SkillLevel
    age_group: AgeGroup
    training_type: TrainingType
    languages: list[str]
    booking_required: bool
    trial: TrialOption
    capacity: int | None
    notes: str | None
    verification_status: VerificationStatus
    last_verified_at: datetime | None
    is_active: bool


class ExceptionIn(BaseModel):
    date: date
    kind: ExceptionKind
    new_start_time: time | None = None
    new_end_time: time | None = None
    new_coach_name: str | None = Field(None, max_length=200)
    reason: str | None = Field(None, max_length=500)

    @model_validator(mode="after")
    def _check(self):
        if self.kind == ExceptionKind.MODIFIED and not (
            self.new_start_time or self.new_end_time or self.new_coach_name
        ):
            raise ValueError("a modification needs a new time or coach")
        if self.new_start_time and self.new_end_time and self.new_end_time <= self.new_start_time:
            raise ValueError("new_end_time must be after new_start_time")
        return self


class ExceptionOut(ApiModel):
    id: int
    template_id: int
    date: date
    kind: ExceptionKind
    new_start_time: time | None
    new_end_time: time | None
    new_coach_name: str | None
    reason: str | None


class ClosureIn(BaseModel):
    location_id: int
    start_date: date
    end_date: date
    reason: str | None = Field(None, max_length=300)

    @model_validator(mode="after")
    def _check(self):
        if self.end_date < self.start_date:
            raise ValueError("end_date must not be before start_date")
        if (self.end_date - self.start_date).days > 120:
            raise ValueError("closures are limited to 120 days")
        return self


class ClosureOut(ApiModel):
    id: int
    location_id: int
    start_date: date
    end_date: date
    reason: str | None


class MembershipPlanIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    kind: PlanKind
    price_huf: Decimal = Field(ge=0, le=1_000_000, decimal_places=2)
    sessions: int | None = Field(None, ge=1, le=200)
    validity_days: int | None = Field(None, ge=1, le=400)
    is_student: bool = False
    sport_slugs: list[str] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def _check(self):
        if self.kind == PlanKind.PASS and not self.sessions:
            raise ValueError("a class pass needs a session count")
        if self.kind == PlanKind.UNLIMITED and not self.validity_days:
            raise ValueError("an unlimited plan needs a validity period")
        return self


class GymPatch(BaseModel):
    description_hu: str | None = Field(None, max_length=5000)
    description_en: str | None = Field(None, max_length=5000)
    website: str | None = Field(None, max_length=500, pattern=r"^https?://")
    email: str | None = Field(None, max_length=200)
    phone: str | None = Field(None, max_length=50)
    instagram: str | None = Field(None, max_length=200)
    facebook: str | None = Field(None, max_length=200)
    has_competition_team: bool | None = None


class OwnerStats(BaseModel):
    weekly_classes: int
    needs_attention: int


class OwnerGymOut(ApiModel):
    id: int
    slug: str
    name: str
    description_hu: str | None
    description_en: str | None
    website: str | None
    email: str | None
    phone: str | None
    instagram: str | None
    facebook: str | None
    has_competition_team: bool
    locations: list[LocationOut]
    classes: list[OwnerClassOut]
    exceptions: list[ExceptionOut]
    closures: list[ClosureOut]
    plans: list[PlanOut]
    pending_changes: int
    open_reports: int
    stats: OwnerStats
