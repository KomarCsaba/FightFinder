from datetime import date, datetime, time

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    SmallInteger,
    String,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import (
    AgeGroup,
    ExceptionKind,
    SkillLevel,
    TrainingType,
    TrialOption,
    VerificationStatus,
)
from app.database.base import Base, TimestampMixin
from app.modules.gyms.models import GymLocation
from app.modules.sports.models import Sport


class ClassTemplate(TimestampMixin, Base):
    """A recurring class: 'every Tuesday 18:00–19:30 beginner Muay Thai'.

    Concrete dated sessions (occurrences) are derived from templates + exceptions,
    see app/modules/schedules/occurrences.py.
    """

    __tablename__ = "class_templates"
    __table_args__ = (
        CheckConstraint("weekday BETWEEN 0 AND 6", name="weekday_range"),
        CheckConstraint("end_time > start_time", name="end_after_start"),
        CheckConstraint("interval_weeks >= 1", name="interval_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    location_id: Mapped[int] = mapped_column(
        ForeignKey("gym_locations.id", ondelete="CASCADE"), index=True
    )
    sport_id: Mapped[int] = mapped_column(ForeignKey("sports.id"), index=True)
    source_id: Mapped[int | None] = mapped_column(ForeignKey("data_sources.id"))
    title: Mapped[str] = mapped_column(String(200))
    coach_name: Mapped[str | None] = mapped_column(String(200))

    # Recurrence: weekly on `weekday` (0 = Monday), every `interval_weeks` weeks,
    # anchored at valid_from. Covers >95% of gym timetables; RRULE can be added later.
    weekday: Mapped[int] = mapped_column(SmallInteger, index=True)
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)
    interval_weeks: Mapped[int] = mapped_column(SmallInteger, default=1)
    valid_from: Mapped[date | None] = mapped_column(Date)
    valid_until: Mapped[date | None] = mapped_column(Date)

    level: Mapped[SkillLevel] = mapped_column(String(20), default=SkillLevel.ALL)
    age_group: Mapped[AgeGroup] = mapped_column(String(20), default=AgeGroup.ADULT)
    training_type: Mapped[TrainingType] = mapped_column(String(20), default=TrainingType.MIXED)
    languages: Mapped[list[str]] = mapped_column(JSON, default=lambda: ["hu"])
    booking_required: Mapped[bool] = mapped_column(default=False)
    trial: Mapped[TrialOption] = mapped_column(String(20), default=TrialOption.UNKNOWN)
    capacity: Mapped[int | None]
    notes: Mapped[str | None] = mapped_column(Text)

    verification_status: Mapped[VerificationStatus] = mapped_column(
        String(20), default=VerificationStatus.UNCERTAIN, index=True
    )
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_active: Mapped[bool] = mapped_column(default=True, index=True)

    location: Mapped[GymLocation] = relationship()
    sport: Mapped[Sport] = relationship()
    exceptions: Mapped[list["ClassException"]] = relationship(
        back_populates="template", cascade="all, delete-orphan"
    )


class ClassException(TimestampMixin, Base):
    """A one-off deviation for a specific date: cancellation, holiday, substitute coach,
    moved time."""

    __tablename__ = "class_exceptions"
    __table_args__ = (UniqueConstraint("template_id", "date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    template_id: Mapped[int] = mapped_column(
        ForeignKey("class_templates.id", ondelete="CASCADE"), index=True
    )
    date: Mapped[date] = mapped_column(Date)
    kind: Mapped[ExceptionKind] = mapped_column(String(20))
    new_start_time: Mapped[time | None] = mapped_column(Time)
    new_end_time: Mapped[time | None] = mapped_column(Time)
    new_coach_name: Mapped[str | None] = mapped_column(String(200))
    reason: Mapped[str | None] = mapped_column(Text)

    template: Mapped[ClassTemplate] = relationship(back_populates="exceptions")


class LocationClosure(Base):
    """Whole-location closure (public holiday, summer break) – cancels every class."""

    __tablename__ = "location_closures"

    id: Mapped[int] = mapped_column(primary_key=True)
    location_id: Mapped[int] = mapped_column(
        ForeignKey("gym_locations.id", ondelete="CASCADE"), index=True
    )
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    reason: Mapped[str | None] = mapped_column(String(300))
