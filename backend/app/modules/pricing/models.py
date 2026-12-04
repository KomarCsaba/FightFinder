from decimal import Decimal

from sqlalchemy import JSON, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import PlanKind
from app.database.base import Base, TimestampMixin


class MembershipPlan(TimestampMixin, Base):
    __tablename__ = "membership_plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    gym_id: Mapped[int] = mapped_column(ForeignKey("gyms.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    kind: Mapped[PlanKind] = mapped_column(String(20))
    price_huf: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    sessions: Mapped[int | None]  # for PASS; None for DROP_IN (=1) and UNLIMITED
    validity_days: Mapped[int | None]  # 30 for monthly, None for drop-in
    is_student: Mapped[bool] = mapped_column(default=False)
    # Restrict to sports (slugs); empty = all sports at the gym
    sport_slugs: Mapped[list[str]] = mapped_column(JSON, default=list)
    # Valid at these locations (ids); empty = every location of the brand
    location_ids: Mapped[list[int]] = mapped_column(JSON, default=list)
