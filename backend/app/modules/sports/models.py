from sqlalchemy import ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class SportCategory(Base):
    """Top level of the sport hierarchy: striking, grappling, mma, self-defense."""

    __tablename__ = "sport_categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(60), unique=True)
    name_hu: Mapped[str] = mapped_column(String(120))
    name_en: Mapped[str] = mapped_column(String(120))
    sort_order: Mapped[int] = mapped_column(default=0)

    sports: Mapped[list["Sport"]] = relationship(back_populates="category")


class Sport(Base):
    __tablename__ = "sports"

    id: Mapped[int] = mapped_column(primary_key=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("sport_categories.id"))
    # Optional parent for sub-disciplines (e.g. No-Gi under BJJ, K-1 under kickbox).
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("sports.id"))
    slug: Mapped[str] = mapped_column(String(60), unique=True)
    name_hu: Mapped[str] = mapped_column(String(120))
    name_en: Mapped[str] = mapped_column(String(120))
    color: Mapped[str] = mapped_column(String(7), default="#FF4D24")
    description_hu: Mapped[str | None] = mapped_column(Text)
    description_en: Mapped[str | None] = mapped_column(Text)

    category: Mapped[SportCategory] = relationship(back_populates="sports")
    parent: Mapped["Sport | None"] = relationship(remote_side="Sport.id")
    aliases: Mapped[list["SportAlias"]] = relationship(
        back_populates="sport", cascade="all, delete-orphan"
    )


class SportAlias(Base):
    """Synonyms so that 'thai box', 'thaibox' and 'muay thai' all resolve to one sport.
    `normalized` is the lowercase, accent-free, whitespace-free key."""

    __tablename__ = "sport_aliases"
    __table_args__ = (UniqueConstraint("normalized"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    sport_id: Mapped[int] = mapped_column(ForeignKey("sports.id", ondelete="CASCADE"))
    alias: Mapped[str] = mapped_column(String(120))
    normalized: Mapped[str] = mapped_column(String(120))

    sport: Mapped[Sport] = relationship(back_populates="aliases")
