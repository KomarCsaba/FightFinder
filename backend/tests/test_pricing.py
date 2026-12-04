from decimal import Decimal as D

from app.core.enums import PlanKind
from app.modules.pricing.optimizer import PlanData, monthly_sessions, optimize_gym

DROP = PlanData(1, "Alkalmi", PlanKind.DROP_IN, D(3500))
TEN = PlanData(2, "10 alkalmas", PlanKind.PASS, D(26000), sessions=10, validity_days=60)
UNL = PlanData(3, "Havi korlátlan", PlanKind.UNLIMITED, D(30000), validity_days=30)
STUDENT = PlanData(4, "Diák havi", PlanKind.UNLIMITED, D(20000), validity_days=30, is_student=True)


def test_design_doc_example():
    r = optimize_gym(12, [DROP, TEN, UNL])
    totals = {s.label: s.total for s in r.alternatives}
    assert totals == {"drop_in_only": D(42000), "passes": D(33000), "unlimited": D(30000)}
    assert r.best.label == "unlimited" and r.best.total == D(30000)
    assert r.savings_vs_drop_in == D(12000)


def test_few_sessions_prefers_drop_in():
    r = optimize_gym(3, [DROP, TEN, UNL])
    assert r.best.total == D(10500)
    assert r.best.purchases[0].quantity == 3


def test_pass_rounding_up():
    # 8 sessions: one 10-pass (26 000) beats 8 drop-ins (28 000)
    r = optimize_gym(8, [DROP, TEN])
    assert r.best.total == D(26000)


def test_student_and_sport_restrictions():
    assert optimize_gym(12, [DROP, UNL, STUDENT]).best.total == D(30000)
    assert optimize_gym(12, [DROP, UNL, STUDENT], student=True).best.total == D(20000)
    bjj_only = PlanData(
        5, "BJJ havi", PlanKind.UNLIMITED, D(15000), validity_days=30, sport_slugs=("bjj",)
    )
    assert optimize_gym(12, [DROP, bjj_only], sports={"bjj"}).best.total == D(15000)
    assert optimize_gym(12, [DROP, bjj_only], sports={"bjj", "mma"}).best.total == D(42000)


def test_short_validity_unlimited_needs_multiple_copies():
    weekly = PlanData(6, "Heti", PlanKind.UNLIMITED, D(9000), validity_days=7)
    r = optimize_gym(12, [weekly])
    assert r.best.total == D(45000)  # ceil(30/7) = 5 copies


def test_no_prices_means_no_solution():
    assert optimize_gym(5, []).best is None
    assert optimize_gym(0, []).best.total == 0


def test_monthly_sessions():
    assert monthly_sessions(0) == 0
    assert monthly_sessions(1) == 5
    assert monthly_sessions(3) == 13
