from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin
from app.modules.geography.models import District


class Gym(TimestampMixin, Base):
    """A gym *brand*. One brand can operate several locations, each with its own
    schedule, prices and coordinates."""

    __tablename__ = "gyms"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(120), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    description_hu: Mapped[str | None] = mapped_column(Text)
    description_en: Mapped[str | None] = mapped_column(Text)
    logo_url: Mapped[str | None] = mapped_column(String(500))
    website: Mapped[str | None] = mapped_column(String(500))
    email: Mapped[str | None] = mapped_column(String(200))
    phone: Mapped[str | None] = mapped_column(String(50))
    instagram: Mapped[str | None] = mapped_column(String(200))
    facebook: Mapped[str | None] = mapped_column(String(200))
    has_competition_team: Mapped[bool] = mapped_column(default=False)
    is_published: Mapped[bool] = mapped_column(default=True)

    locations: Mapped[list["GymLocation"]] = relationship(
        back_populates="gym", cascade="all, delete-orphan"
    )


class GymLocation(TimestampMixin, Base):
    __tablename__ = "gym_locations"

    id: Mapped[int] = mapped_column(primary_key=True)
    gym_id: Mapped[int] = mapped_column(ForeignKey("gyms.id", ondelete="CASCADE"), index=True)
    district_id: Mapped[int | None] = mapped_column(ForeignKey("districts.id"), index=True)
    slug: Mapped[str] = mapped_column(String(160), unique=True)
    name: Mapped[str] = mapped_column(String(200))  # e.g. "Downtown" or brand name if single
    address: Mapped[str] = mapped_column(String(300))
    postal_code: Mapped[str | None] = mapped_column(String(10))
    # WGS84. Stored as plain numerics so the core runs on any SQL backend; a PostGIS
    # geography column + GiST index is added in production (docs/adr/0002).
    latitude: Mapped[float] = mapped_column(Numeric(9, 6))
    longitude: Mapped[float] = mapped_column(Numeric(9, 6))
    # Free-form but validated lists: ["ring", "cage", "tatami", "bags"]
    facilities: Mapped[list[str]] = mapped_column(JSON, default=list)
    amenities: Mapped[list[str]] = mapped_column(JSON, default=list)  # shower, parking...
    gear_rental: Mapped[bool] = mapped_column(default=False)
    accepted_passes: Mapped[list[str]] = mapped_column(JSON, default=list)  # e.g. ["multisport"]
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    gym: Mapped[Gym] = relationship(back_populates="locations")
    district: Mapped[District | None] = relationship()
