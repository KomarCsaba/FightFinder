import secrets

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin
from app.modules.schedules.models import ClassTemplate


def new_calendar_token() -> str:
    return secrets.token_urlsafe(24)


class TrainingPlan(TimestampMixin, Base):
    __tablename__ = "training_plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    # Secret, revocable token for the read-only iCalendar subscription URL.
    calendar_token: Mapped[str] = mapped_column(String(64), unique=True, default=new_calendar_token)

    items: Mapped[list["TrainingPlanItem"]] = relationship(
        back_populates="plan", cascade="all, delete-orphan"
    )


class TrainingPlanItem(TimestampMixin, Base):
    __tablename__ = "training_plan_items"
    __table_args__ = (UniqueConstraint("plan_id", "class_template_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = mapped_column(
        ForeignKey("training_plans.id", ondelete="CASCADE"), index=True
    )
    class_template_id: Mapped[int] = mapped_column(
        ForeignKey("class_templates.id", ondelete="CASCADE"), index=True
    )

    plan: Mapped[TrainingPlan] = relationship(back_populates="items")
    template: Mapped[ClassTemplate] = relationship()
