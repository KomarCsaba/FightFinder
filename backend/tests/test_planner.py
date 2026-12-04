from decimal import Decimal as D

from app.core.enums import PlanKind
from app.modules.optimizer.planner import BusyBlock, Candidate, PlannerRequest, solve
from app.modules.pricing.optimizer import PlanData
from app.modules.routing.estimator import HeuristicEstimator

EST = HeuristicEstimator()
A = (47.4985, 19.0640)  # gym 1
B = (47.5600, 19.0900)  # gym 2, ~7 km away

PLANS = {
    1: [
        PlanData(1, "drop", PlanKind.DROP_IN, D(3000)),
        PlanData(2, "unl", PlanKind.UNLIMITED, D(25000), validity_days=30),
    ],
    2: [
        PlanData(3, "drop", PlanKind.DROP_IN, D(4000)),
        PlanData(4, "unl", PlanKind.UNLIMITED, D(30000), validity_days=30),
    ],
}


def c(tid, gym, wd, s, e, loc=None, travel=10, pref=False):
    lat, lon = A if gym == 1 else B
    return Candidate(tid, gym, loc or gym, "kickboxing", wd, s * 60, e * 60, lat, lon, travel, pref)


def test_respects_target_and_rest_days():
    cands = [c(i, 1, i, 18, 19) for i in range(7)]
    r = solve(PlannerRequest(cands, PLANS, sessions_per_week=7, min_rest_days=2), EST)
    assert len(r.classes) == 5
    assert len({p.weekday for p in r.classes}) == 5


def test_no_overlap_and_travel_between_gyms():
    cands = [c(1, 1, 0, 18, 19), c(2, 2, 0, 19, 20), c(3, 1, 0, 18, 19, travel=5)]
    r = solve(PlannerRequest(cands, PLANS, sessions_per_week=2, min_rest_days=0), EST)
    # 1 and 3 overlap; 1/3 -> 2 needs ~30 min of travel but has 0 min gap
    assert len(r.classes) == 1


def test_budget_is_hard_constraint():
    cands = [c(i, 1, i, 18, 19) for i in range(5)] + [c(10 + i, 2, i, 7, 8) for i in range(5)]
    req = PlannerRequest(
        cands, PLANS, sessions_per_week=6, min_rest_days=1, max_monthly_cost=D(25000)
    )
    r = solve(req, EST, "cheapest")
    assert r.monthly_cost <= 25000
    assert {p.gym_id for p in r.classes} == {1}
    assert len(r.classes) == 5  # five weekdays available at gym 1


def test_busy_blocks_and_max_travel():
    cands = [c(1, 1, 0, 9, 10), c(2, 1, 1, 18, 19), c(3, 2, 2, 18, 19, travel=45)]
    req = PlannerRequest(
        cands,
        PLANS,
        sessions_per_week=3,
        min_rest_days=0,
        busy=[BusyBlock(0, 8 * 60, 17 * 60)],
        max_travel_minutes=30,
    )
    r = solve(req, EST)
    assert [p.template_id for p in r.classes] == [2]


def test_preferences_steer_choice():
    cands = [c(1, 1, 0, 18, 19), c(2, 2, 0, 18, 19, pref=True)]
    r = solve(PlannerRequest(cands, PLANS, sessions_per_week=1, min_rest_days=0), EST, "best_match")
    assert [p.template_id for p in r.classes] == [2]
    r = solve(PlannerRequest(cands, PLANS, sessions_per_week=1, min_rest_days=0), EST, "cheapest")
    assert [p.template_id for p in r.classes] == [1]
