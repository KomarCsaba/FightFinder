from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import GymMemberRole, ReviewStatus, UserRole
from app.database.base import Base, TimestampMixin
from app.modules.gyms.models import Gym


class User(TimestampMixin, Base):
    """Local profile for a Supabase Auth user (id = Supabase `sub`, a UUID)."""

    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    email: Mapped[str | None] = mapped_column(String(320), index=True)
    display_name: Mapped[str | None] = mapped_column(String(120))
    role: Mapped[UserRole] = mapped_column(String(20), default=UserRole.USER)
    locale: Mapped[str] = mapped_column(String(5), default="hu")

    memberships: Mapped[list["GymMember"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class GymMember(TimestampMixin, Base):
    """Per-gym permission: a user may manage exactly the gyms listed here."""

    __tablename__ = "gym_members"
    __table_args__ = (UniqueConstraint("user_id", "gym_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    gym_id: Mapped[int] = mapped_column(ForeignKey("gyms.id", ondelete="CASCADE"), index=True)
    role: Mapped[GymMemberRole] = mapped_column(String(20), default=GymMemberRole.OWNER)

    user: Mapped[User] = relationship(back_populates="memberships")
    gym: Mapped[Gym] = relationship()


class GymClaim(TimestampMixin, Base):
    """'I represent this gym' request; an admin verifies it before access is granted."""

    __tablename__ = "gym_claims"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    gym_id: Mapped[int] = mapped_column(ForeignKey("gyms.id", ondelete="CASCADE"), index=True)
    message: Mapped[str] = mapped_column(Text)
    evidence_url: Mapped[str | None] = mapped_column(String(500))
    contact_phone: Mapped[str | None] = mapped_column(String(50))
    status: Mapped[ReviewStatus] = mapped_column(
        String(20), default=ReviewStatus.PENDING, index=True
    )
    reviewed_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_note: Mapped[str | None] = mapped_column(Text)

    user: Mapped[User] = relationship(foreign_keys=[user_id])
    gym: Mapped[Gym] = relationship()


class AuditLog(Base):
    """Append-only record of every privileged write (owner, moderator, admin)."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    actor_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    action: Mapped[str] = mapped_column(String(60), index=True)
    entity_type: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[str] = mapped_column(String(40))
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
