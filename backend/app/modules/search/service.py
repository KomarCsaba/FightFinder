"""Training search: filter recurring templates in SQL, expand to dated occurrences,
then apply time window / travel / price filters and sort."""

from dataclasses import dataclass
from datetime import date, time
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.enums import (
    AgeGroup,
    PlanKind,
    SkillLevel,
    TrainingType,
    TrialOption,
    VerificationStatus,
)
from app.modules.gyms.models import GymLocation
from app.modules.pricing.models import MembershipPlan
from app.modules.routing.estimator import TravelEstimate, TravelTimeEstimator
from app.modules.schedules.models import ClassException, ClassTemplate, LocationClosure
from app.modules.schedules.occurrences import (
    ClosureData,
    ExceptionData,
    Occurrence,
    TemplateData,
    expand,
)
from app.modules.sports.service import sport_ids_from_slugs_or_text

TRUSTED = (VerificationStatus.OWNER_CONFIRMED, VerificationStatus.SOURCE_VERIFIED)


@dataclass
class SearchFilters:
    date_from: date
    date_to: date
    sports: list[str] | None = None
    weekdays: list[int] | None = None
    start_after: time | None = None
    end_before: time | None = None
    levels: list[SkillLevel] | None = None
    training_types: list[TrainingType] | None = None
    age_group: AgeGroup | None = None
    districts: list[str] | None = None
    gym_slug: str | None = None
    language: str | None = None
    trial: bool | None = None  # only classes offering a (free or paid) trial
    free_trial: bool | None = None
    gear_rental: bool | None = None
    accepted_pass: str | None = None
    verified_only: bool = False
    include_cancelled: bool = False
    origin: tuple[float, float] | None = None
    max_travel_minutes: int | None = None
    max_drop_in_price: Decimal | None = None
    sort: str = "start"  # start | travel | price


@dataclass
class SearchHit:
    occurrence: Occurrence
    template: ClassTemplate
    travel: TravelEstimate | None
    drop_in_price: Decimal | None


def _template_data(t: ClassTemplate) -> TemplateData:
    return TemplateData(
        t.id,
        t.location_id,
        t.weekday,
        t.start_time,
        t.end_time,
        t.interval_weeks,
        t.valid_from,
        t.valid_until,
        t.coach_name,
    )


def load_occurrences(
    db: Session, templates: list[ClassTemplate], start: date, end: date, include_cancelled: bool
) -> list[Occurrence]:
    ids = [t.id for t in templates]
    loc_ids = {t.location_id for t in templates}
    if not ids:
        return []
    exceptions = db.scalars(
        select(ClassException).where(
            ClassException.template_id.in_(ids), ClassException.date.between(start, end)
        )
    )
    closures = db.scalars(
        select(LocationClosure).where(
            LocationClosure.location_id.in_(loc_ids),
            LocationClosure.start_date <= end,
            LocationClosure.end_date >= start,
        )
    )
    return expand(
        [_template_data(t) for t in templates],
        [
            ExceptionData(
                e.template_id,
                e.date,
                e.kind,
                e.new_start_time,
                e.new_end_time,
                e.new_coach_name,
                e.reason,
            )
            for e in exceptions
        ],
        [ClosureData(c.location_id, c.start_date, c.end_date, c.reason) for c in closures],
        start,
        end,
        include_cancelled=include_cancelled,
    )


def drop_in_prices(db: Session, gym_ids: set[int]) -> dict[int, Decimal]:
    rows = db.scalars(
        select(MembershipPlan).where(
            MembershipPlan.gym_id.in_(gym_ids),
            MembershipPlan.kind == PlanKind.DROP_IN,
            MembershipPlan.is_student.is_(False),
        )
    )
    out: dict[int, Decimal] = {}
    for p in rows:
        out[p.gym_id] = min(out.get(p.gym_id, p.price_huf), p.price_huf)
    return out


def search(db: Session, f: SearchFilters, estimator: TravelTimeEstimator) -> list[SearchHit]:
    from app.modules.geography.models import District
    from app.modules.gyms.models import Gym

    q = (
        select(ClassTemplate)
        .join(ClassTemplate.location)
        .join(GymLocation.gym)
        .options(
            joinedload(ClassTemplate.location).joinedload(GymLocation.gym),
            joinedload(ClassTemplate.location).joinedload(GymLocation.district),
            joinedload(ClassTemplate.sport),
        )
        .where(ClassTemplate.is_active.is_(True), Gym.is_published.is_(True))
    )
    if f.sports:
        ids = sport_ids_from_slugs_or_text(db, f.sports)
        if not ids:
            return []
        q = q.where(ClassTemplate.sport_id.in_(ids))
    if f.weekdays:
        q = q.where(ClassTemplate.weekday.in_(f.weekdays))
    if f.levels:
        # 'all levels' classes match every level filter
        q = q.where(ClassTemplate.level.in_([*f.levels, SkillLevel.ALL]))
    if f.training_types:
        q = q.where(ClassTemplate.training_type.in_(f.training_types))
    if f.age_group:
        q = q.where(ClassTemplate.age_group == f.age_group)
    if f.districts:
        q = q.join(GymLocation.district).where(District.slug.in_(f.districts))
    if f.gym_slug:
        q = q.where(Gym.slug == f.gym_slug)
    if f.trial:
        q = q.where(ClassTemplate.trial.in_([TrialOption.FREE, TrialOption.PAID]))
    if f.free_trial:
        q = q.where(ClassTemplate.trial == TrialOption.FREE)
    if f.gear_rental:
        q = q.where(GymLocation.gear_rental.is_(True))
    if f.verified_only:
        q = q.where(ClassTemplate.verification_status.in_(TRUSTED))

    templates = list(db.scalars(q).unique())
    # JSON-array filters (portable; GIN-indexed jsonb containment in production)
    if f.language:
        templates = [t for t in templates if f.language in (t.languages or [])]
    if f.accepted_pass:
        templates = [t for t in templates if f.accepted_pass in (t.location.accepted_passes or [])]

    travel: dict[int, TravelEstimate] = {}
    if f.origin:
        for loc in {t.location for t in templates}:
            travel[loc.id] = estimator.estimate(
                f.origin[0], f.origin[1], float(loc.latitude), float(loc.longitude)
            )
        if f.max_travel_minutes is not None:
            templates = [
                t for t in templates if travel[t.location_id].minutes <= f.max_travel_minutes
            ]

    prices = drop_in_prices(db, {t.location.gym_id for t in templates})
    if f.max_drop_in_price is not None:
        templates = [
            t
            for t in templates
            if t.location.gym_id in prices and prices[t.location.gym_id] <= f.max_drop_in_price
        ]

    by_id = {t.id: t for t in templates}
    hits: list[SearchHit] = []
    for occ in load_occurrences(db, templates, f.date_from, f.date_to, f.include_cancelled):
        if f.start_after and occ.start_time < f.start_after:
            continue
        if f.end_before and occ.end_time > f.end_before:
            continue
        t = by_id[occ.template_id]
        hits.append(SearchHit(occ, t, travel.get(t.location_id), prices.get(t.location.gym_id)))

    if f.sort == "travel" and f.origin:
        hits.sort(
            key=lambda h: (
                h.travel.minutes if h.travel else 10**6,
                h.occurrence.date,
                h.occurrence.start_time,
            )
        )
    elif f.sort == "price":
        hits.sort(
            key=lambda h: (
                h.drop_in_price if h.drop_in_price is not None else Decimal(10**9),
                h.occurrence.date,
                h.occurrence.start_time,
            )
        )
    return hits
