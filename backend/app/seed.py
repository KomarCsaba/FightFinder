"""Load seed data (sports taxonomy, districts, fictional sample gyms).

    python -m app.seed [--data-dir ../data/seed] [--no-samples]

Idempotent: existing rows (matched by slug) are left untouched.
"""

import argparse
import json
import os
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

import app.database.models  # noqa: F401
from app.core.enums import SourceKind
from app.core.text import normalize_key
from app.core.timeutil import BUDAPEST, parse_hhmm
from app.modules.geography.models import City, District
from app.modules.gyms.models import Gym, GymLocation
from app.modules.pricing.models import MembershipPlan
from app.modules.quality.models import DataSource
from app.modules.schedules.models import ClassTemplate, LocationClosure
from app.modules.sports.models import Sport, SportAlias, SportCategory

DEFAULT_DIR = Path(
    os.environ.get("FF_SEED_DIR", Path(__file__).resolve().parents[2] / "data" / "seed")
)


def seed_geography(db: Session, data: dict) -> None:
    for c in data["cities"]:
        city = db.scalar(select(City).where(City.slug == c["slug"]))
        if not city:
            city = City(**{k: v for k, v in c.items() if k != "districts"})
            db.add(city)
            db.flush()
        for d in c["districts"]:
            if not db.scalar(select(District).where(District.slug == d["slug"])):
                db.add(District(city_id=city.id, **d))
    db.flush()


def seed_sports(db: Session, data: dict) -> None:
    pending_parents: list[tuple[Sport, str]] = []
    for c in data["categories"]:
        cat = db.scalar(select(SportCategory).where(SportCategory.slug == c["slug"]))
        if not cat:
            cat = SportCategory(**{k: v for k, v in c.items() if k != "sports"})
            db.add(cat)
            db.flush()
        for s in c["sports"]:
            if db.scalar(select(Sport).where(Sport.slug == s["slug"])):
                continue
            sport = Sport(
                category_id=cat.id,
                **{k: v for k, v in s.items() if k not in ("aliases", "parent")},
            )
            db.add(sport)
            seen = set()
            for alias in [*s["aliases"], s["name_hu"], s["name_en"], s["slug"]]:
                key = normalize_key(alias)
                if key and key not in seen:
                    seen.add(key)
                    sport.aliases.append(SportAlias(alias=alias, normalized=key))
            if "parent" in s:
                pending_parents.append((sport, s["parent"]))
    db.flush()
    for sport, parent_slug in pending_parents:
        sport.parent_id = db.scalar(select(Sport.id).where(Sport.slug == parent_slug))
    db.flush()


def seed_gyms(db: Session, data: dict) -> None:
    sports = {s.slug: s.id for s in db.scalars(select(Sport))}
    districts = {d.slug: d.id for d in db.scalars(select(District))}
    now = datetime.now(BUDAPEST)
    for g in data["gyms"]:
        if db.scalar(select(Gym).where(Gym.slug == g["slug"])):
            continue
        gym = Gym(**{k: v for k, v in g.items() if k not in ("locations", "plans")})
        db.add(gym)
        db.flush()
        source = DataSource(
            gym_id=gym.id,
            kind=SourceKind.MANUAL,
            usage_permitted=True,
            notes="Fictional sample data",
        )
        db.add(source)
        db.flush()
        for loc in g["locations"]:
            location = GymLocation(
                gym_id=gym.id,
                district_id=districts.get(loc["district"]),
                slug=loc["slug"],
                name=loc["name"],
                address=loc["address"],
                latitude=Decimal(str(loc["lat"])),
                longitude=Decimal(str(loc["lng"])),
                facilities=loc.get("facilities", []),
                amenities=loc.get("amenities", []),
                gear_rental=loc.get("gear_rental", False),
                accepted_passes=loc.get("accepted_passes", []),
                last_verified_at=now,
            )
            db.add(location)
            db.flush()
            for c in loc.get("classes", []):
                db.add(
                    ClassTemplate(
                        location_id=location.id,
                        sport_id=sports[c["sport"]],
                        source_id=source.id,
                        title=c["title"],
                        coach_name=c.get("coach"),
                        weekday=c["weekday"],
                        start_time=parse_hhmm(c["start"]),
                        end_time=parse_hhmm(c["end"]),
                        level=c["level"],
                        training_type=c["training_type"],
                        languages=c["languages"],
                        trial=c["trial"],
                        verification_status=c["verification_status"],
                        last_verified_at=now,
                    )
                )
            for cl in loc.get("closures", []):
                db.add(
                    LocationClosure(
                        location_id=location.id,
                        start_date=date.fromisoformat(cl["start"]),
                        end_date=date.fromisoformat(cl["end"]),
                        reason=cl.get("reason"),
                    )
                )
        for p in g.get("plans", []):
            db.add(
                MembershipPlan(
                    gym_id=gym.id,
                    name=p["name"],
                    kind=p["kind"],
                    price_huf=Decimal(p["price"]),
                    sessions=p.get("sessions"),
                    validity_days=p.get("validity_days"),
                    is_student=p.get("is_student", False),
                    sport_slugs=p.get("sport_slugs", []),
                )
            )
    db.flush()


def run(db: Session, data_dir: Path = DEFAULT_DIR, samples: bool = True) -> None:
    load = lambda name: json.loads((data_dir / name).read_text(encoding="utf-8"))  # noqa: E731
    seed_geography(db, load("geography.json"))
    seed_sports(db, load("sports.json"))
    if samples:
        seed_gyms(db, load("sample_gyms.json"))
    db.commit()


def main() -> None:
    from app.database.session import SessionLocal

    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DIR)
    parser.add_argument("--no-samples", action="store_true")
    args = parser.parse_args()
    with SessionLocal() as db:
        run(db, args.data_dir, samples=not args.no_samples)
    print("Seed complete.")


if __name__ == "__main__":
    main()
