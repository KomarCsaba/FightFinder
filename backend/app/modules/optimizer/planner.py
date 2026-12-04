"""Automatic weekly training plan generator (Google OR-Tools CP-SAT).

Hard constraints
  * no overlapping classes, including travel time between consecutive same-day classes
  * busy blocks (work, university) are respected
  * monthly membership cost <= budget (exact, via per-gym cost tables from the
    membership optimizer)
  * only classes with acceptable level and within max travel time from origin
  * at least `min_rest_days` days without training, at most `max_per_day` classes/day
Soft objectives (weights depend on the requested variant)
  * hit the target number of sessions, prefer favourite sports/gyms
  * low cost, low travel, balanced load across the week
"""

from dataclasses import dataclass, field
from decimal import Decimal

from ortools.sat.python import cp_model

from app.modules.pricing.optimizer import PlanData, monthly_sessions, optimize_gym
from app.modules.routing.estimator import TravelTimeEstimator


@dataclass(frozen=True)
class Candidate:
    template_id: int
    gym_id: int
    location_id: int
    sport_slug: str
    weekday: int
    start_min: int
    end_min: int
    lat: float
    lon: float
    travel_from_origin_min: int = 0
    preferred: bool = False


@dataclass(frozen=True)
class BusyBlock:
    weekday: int
    start_min: int
    end_min: int


@dataclass
class PlannerRequest:
    candidates: list[Candidate]
    plans_by_gym: dict[int, list[PlanData]]
    sessions_per_week: int
    max_monthly_cost: Decimal | None = None
    max_travel_minutes: int | None = None
    min_rest_days: int = 1
    max_per_day: int = 2
    busy: list[BusyBlock] = field(default_factory=list)
    student: bool = False
    buffer_minutes: int = 10  # changing, arriving early
    time_limit_s: float = 5.0


@dataclass
class PlannedClass:
    template_id: int
    weekday: int
    start_min: int
    end_min: int
    gym_id: int


@dataclass
class PlanResult:
    variant: str
    classes: list[PlannedClass]
    monthly_cost: Decimal
    weekly_travel_minutes: int
    status: str


VARIANTS = {
    # (count, preference, cost per 1000 HUF, travel per minute, balance)
    "best_match": (1000, 60, 2, 1, 5),
    "cheapest": (1000, 10, 30, 1, 1),
    "least_travel": (1000, 10, 2, 15, 1),
}


def _overlaps(a: tuple[int, int], b: tuple[int, int]) -> bool:
    return a[0] < b[1] and b[0] < a[1]


def solve(
    req: PlannerRequest, estimator: TravelTimeEstimator, variant: str = "best_match"
) -> PlanResult:
    w_count, w_pref, w_cost, w_travel, w_balance = VARIANTS[variant]
    cands = [
        c
        for c in req.candidates
        if (req.max_travel_minutes is None or c.travel_from_origin_min <= req.max_travel_minutes)
        and not any(
            b.weekday == c.weekday and _overlaps((c.start_min, c.end_min), (b.start_min, b.end_min))
            for b in req.busy
        )
    ]
    m = cp_model.CpModel()
    x = [m.new_bool_var(f"x{i}") for i in range(len(cands))]

    # Pairwise conflicts on the same day, including travel time between locations.
    for i in range(len(cands)):
        for j in range(i + 1, len(cands)):
            a, b = cands[i], cands[j]
            if a.weekday != b.weekday:
                continue
            if a.template_id == b.template_id:
                m.add(x[i] + x[j] <= 1)
                continue
            first, second = (a, b) if a.start_min <= b.start_min else (b, a)
            gap = second.start_min - first.end_min
            travel = 0
            if first.location_id != second.location_id:
                travel = estimator.estimate(first.lat, first.lon, second.lat, second.lon).minutes
            buffer = req.buffer_minutes if first.location_id != second.location_id else 0
            if gap < travel + buffer:  # also catches real overlaps (gap < 0)
                m.add(x[i] + x[j] <= 1)

    # Days, rest days, per-day cap.
    day_used = [m.new_bool_var(f"d{d}") for d in range(7)]
    per_day = []
    for d in range(7):
        idx = [i for i, c in enumerate(cands) if c.weekday == d]
        cnt = sum(x[i] for i in idx) if idx else 0
        per_day.append(cnt)
        if idx:
            m.add(cnt <= req.max_per_day)
            m.add(cnt >= 1).only_enforce_if(day_used[d])
            m.add(cnt == 0).only_enforce_if(day_used[d].Not())
        else:
            m.add(day_used[d] == 0)
    m.add(sum(day_used) <= 7 - req.min_rest_days)

    total = sum(x)
    m.add(total <= req.sessions_per_week)

    # Exact monthly cost per gym: choose weekly count k with precomputed cheapest cost.
    cost_terms = []
    cost_exprs = []
    gyms = sorted({c.gym_id for c in cands})
    for g in gyms:
        idx = [i for i, c in enumerate(cands) if c.gym_id == g]
        sports = {cands[i].sport_slug for i in idx}
        kmax = min(len(idx), req.sessions_per_week)
        ys = []
        for k in range(kmax + 1):
            res = optimize_gym(
                monthly_sessions(k), req.plans_by_gym.get(g, []), sports, req.student
            )
            if res.best is None:
                continue  # no price info for this count -> disallowed
            y = m.new_bool_var(f"y{g}_{k}")
            ys.append((k, y, int(res.best.total)))
        if not ys:
            for i in idx:
                m.add(x[i] == 0)
            continue
        m.add_exactly_one(y for _, y, _ in ys)
        m.add(sum(x[i] for i in idx) == sum(k * y for k, y, _ in ys))
        expr = sum(c * y for _, y, c in ys)
        cost_exprs.append(expr)
        cost_terms.append((g, ys))
    total_cost = sum(cost_exprs) if cost_exprs else 0
    if req.max_monthly_cost is not None and cost_exprs:
        m.add(total_cost <= int(req.max_monthly_cost))

    # Load balance: penalise the busiest day.
    max_day = m.new_int_var(0, req.max_per_day, "maxday")
    for cnt in per_day:
        if not isinstance(cnt, int):
            m.add(max_day >= cnt)

    travel = sum(2 * c.travel_from_origin_min * x[i] for i, c in enumerate(cands))
    pref = sum(x[i] for i, c in enumerate(cands) if c.preferred)
    # Scale cost into thousands of HUF to keep magnitudes comparable.
    objective = (
        w_count * 1000 * total
        + w_pref * 1000 * pref
        - w_cost * total_cost
        - w_travel * travel
        - w_balance * 1000 * max_day
    )
    m.maximize(objective)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = req.time_limit_s
    solver.parameters.num_workers = 4
    status = solver.solve(m)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return PlanResult(variant, [], Decimal(0), 0, solver.status_name(status).lower())

    chosen = [c for i, c in enumerate(cands) if solver.boolean_value(x[i])]
    cost = Decimal(0)
    for _, ys in cost_terms:
        for _, y, c in ys:
            if solver.boolean_value(y):
                cost += Decimal(c)
    return PlanResult(
        variant=variant,
        classes=sorted(
            (
                PlannedClass(c.template_id, c.weekday, c.start_min, c.end_min, c.gym_id)
                for c in chosen
            ),
            key=lambda p: (p.weekday, p.start_min),
        ),
        monthly_cost=cost,
        weekly_travel_minutes=sum(2 * c.travel_from_origin_min for c in chosen),
        status="optimal" if status == cp_model.OPTIMAL else "feasible",
    )
