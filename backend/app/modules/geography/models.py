from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class City(Base):
    __tablename__ = "cities"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    name_hu: Mapped[str] = mapped_column(String(120))
    name_en: Mapped[str] = mapped_column(String(120))
    country_code: Mapped[str] = mapped_column(String(2), default="HU")
    timezone: Mapped[str] = mapped_column(String(64), default="Europe/Budapest")

    districts: Mapped[list["District"]] = relationship(back_populates="city")


class District(Base):
    __tablename__ = "districts"

    id: Mapped[int] = mapped_column(primary_key=True)
    city_id: Mapped[int] = mapped_column(ForeignKey("cities.id", ondelete="CASCADE"))
    slug: Mapped[str] = mapped_column(String(80), unique=True)  # e.g. "11-kerulet"
    number: Mapped[int | None]  # Budapest district number (1–23)
    name_hu: Mapped[str] = mapped_column(String(120))  # "XI. kerület"
    name_en: Mapped[str] = mapped_column(String(120))  # "District XI"

    city: Mapped[City] = relationship(back_populates="districts")
