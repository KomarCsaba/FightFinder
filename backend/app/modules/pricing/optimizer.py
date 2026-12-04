"""Membership optimizer: cheapest way to cover N sessions per month at one gym.

Exact dynamic programming over session count (unbounded knapsack with 'cover at
least k' semantics), Decimal arithmetic throughout. Unlimited plans are compared
separately since they cover any count.
"""

import math
from dataclasses import dataclass, field
from decimal import Decimal

from app.core.enums import PlanKind

MONTH_DAYS = 30


@dataclass(frozen=True)
class PlanData:
    id: int
    name: str
    kind: PlanKind
    price: Decimal
    sessions: int | None = None
    validity_days: int | None = None
    sport_slugs: tuple[str, ...] = ()
    is_student: bool = False


@dataclass
class Purchase:
    plan_id: int
    name: str
    quantity: int
    unit_price: Decimal

    @property
    def total(self) -> Decimal:
        return self.unit_price * self.quantity


@dataclass
class Solution:
    label: str  # "drop_in_only" | "passes" | "unlimited" | "best"
    total: Decimal
    purchases: list[Purchase] = field(default_factory=list)


@dataclass
class GymResult:
    sessions: int
    best: Solution | None
    alternatives: list[Solution]
    savings_vs_drop_in: Decimal | None


def applicable(plans: list[PlanData], sports: set[str], student: bool) -> list[PlanData]:
    out = []
    for p in plans:
        if p.is_student and not student:
            continue
        if p.sport_slugs and not sports.issubset(set(p.sport_slugs)):
            continue
        out.append(p)
    return out


def _copies_per_month(validity_days: int | None) -> int:
    if not validity_days or validity_days >= MONTH_DAYS:
        return 1
    return math.ceil(MONTH_DAYS / validity_days)


def _cover(n: int, items: list[tuple[PlanData, int]]) -> tuple[Decimal, dict[int, int]] | None:
    """items: (plan, sessions_per_unit). Min cost to cover >= n sessions."""
    if n == 0:
        return Decimal(0), {}
    if not items:
        return None
    inf = None
    cost: list[Decimal | None] = [Decimal(0)] + [inf] * n
    choice: list[tuple[int, int] | None] = [None] * (n + 1)  # (item index, prev k)
    for k in range(1, n + 1):
        for idx, (plan, units) in enumerate(items):
            prev = max(0, k - units)
            if cost[prev] is None:
                continue
            c = cost[prev] + plan.price
            if cost[k] is None or c < cost[k]:
                cost[k], choice[k] = c, (idx, prev)
    if cost[n] is None:
        return None
    counts: dict[int, int] = {}
    k = n
    while k > 0:
        idx, prev = choice[k]  # type: ignore[misc]
        counts[idx] = counts.get(idx, 0) + 1
        k = prev
    return cost[n], counts


def _purchases(items: list[tuple[PlanData, int]], counts: dict[int, int]) -> list[Purchase]:
    return [
        Purchase(items[i][0].id, items[i][0].name, q, items[i][0].price)
        for i, q in sorted(counts.items())
    ]


def optimize_gym(
    sessions: int, plans: list[PlanData], sports: set[str] | None = None, student: bool = False
) -> GymResult:
    usable = applicable(plans, sports or set(), student)
    drop_ins = [(p, 1) for p in usable if p.kind == PlanKind.DROP_IN]
    passes = [(p, p.sessions or 1) for p in usable if p.kind == PlanKind.PASS]
    alternatives: list[Solution] = []

    drop_only = _cover(sessions, drop_ins)
    if drop_only:
        alternatives.append(
            Solution("drop_in_only", drop_only[0], _purchases(drop_ins, drop_only[1]))
        )

    if passes:
        mixed_items = drop_ins + passes
        mixed = _cover(sessions, mixed_items)
        if mixed and any(i >= len(drop_ins) for i in mixed[1]):
            alternatives.append(Solution("passes", mixed[0], _purchases(mixed_items, mixed[1])))

    for p in usable:
        if p.kind == PlanKind.UNLIMITED and sessions > 0:
            q = _copies_per_month(p.validity_days)
            alternatives.append(
                Solution("unlimited", p.price * q, [Purchase(p.id, p.name, q, p.price)])
            )

    if sessions == 0:
        alternatives = [Solution("none", Decimal(0))]
    best = min(alternatives, key=lambda s: (s.total, len(s.purchases)), default=None)
    savings = (drop_only[0] - best.total) if (best and drop_only) else None
    return GymResult(sessions, best, alternatives, savings)


def monthly_sessions(weekly: int) -> int:
    """Average sessions per month for a weekly frequency (52 weeks / 12 months)."""
    return math.ceil(weekly * 52 / 12)
