from datetime import date, timedelta

NEXT_MONDAY = date.today() + timedelta(days=(7 - date.today().weekday()) % 7 or 7)
WEEK = {
    "date_from": NEXT_MONDAY.isoformat(),
    "date_to": (NEXT_MONDAY + timedelta(days=6)).isoformat(),
}


def test_health(client):
    assert client.get("/healthz").json() == {"status": "ok"}


def test_sports_hierarchy_and_synonyms(client):
    cats = client.get("/api/v1/sports").json()
    assert [c["slug"] for c in cats] == ["striking", "grappling", "mma", "self-defense"]
    for q in ["thai box", "Thaibox", "muay-thai", "MUAY THAI"]:
        assert client.get("/api/v1/sports/resolve", params={"q": q}).json()["slug"] == "muay-thai"
    assert (
        client.get("/api/v1/sports/resolve", params={"q": "thai bx"}).json()["slug"] == "muay-thai"
    )
    assert client.get("/api/v1/sports/resolve", params={"q": "golf"}).status_code == 404


def test_gyms_list_and_detail(client):
    gyms = client.get("/api/v1/gyms").json()
    assert len(gyms) == 6
    assert (
        client.get("/api/v1/gyms", params={"sport": "bjj"}).json()[0]["slug"]
        == "minta-grappling-team"
    )
    combat = client.get("/api/v1/gyms/minta-combat-gym").json()
    assert len(combat["locations"]) == 2  # one brand, multiple locations
    assert {p["kind"] for p in combat["plans"]} == {"drop_in", "pass", "unlimited"}
    assert client.get("/api/v1/gyms/nope").status_code == 404


def test_search_by_sport_day_time_level(client):
    params = {
        **WEEK,
        "sports": "kickbox,muay-thai",
        "day": "tuesday",
        "start_after": "17:00",
        "level": "beginner",
    }
    items = client.get("/api/v1/classes", params=params).json()["items"]
    assert items, "expected beginner classes on Tuesday"
    for it in items:
        assert it["sport"]["slug"] in {"kickboxing", "k1", "muay-thai"}
        assert date.fromisoformat(it["date"]).weekday() == 1
        assert it["start_time"] >= "17:00"
        assert it["level"] in {"beginner", "all"}


def test_search_parent_sport_includes_children(client):
    items = client.get("/api/v1/classes", params={**WEEK, "sports": "bjj"}).json()["items"]
    assert "no-gi" in {i["sport"]["slug"] for i in items}


def test_search_travel_and_price(client):
    origin = {"lat": 47.4979, "lng": 19.0402}  # Budapest centre
    near = client.get(
        "/api/v1/classes", params={**WEEK, **origin, "max_travel_minutes": 20, "sort": "travel"}
    ).json()
    assert near["total"] > 0
    mins = [i["travel"]["minutes"] for i in near["items"]]
    assert mins == sorted(mins) and max(mins) <= 20
    cheap = client.get("/api/v1/classes", params={**WEEK, "max_price": 3000}).json()["items"]
    assert cheap and all(float(i["drop_in_price_huf"]) <= 3000 for i in cheap)


def test_search_verified_only_and_language(client):
    items = client.get("/api/v1/classes", params={**WEEK, "verified_only": True}).json()["items"]
    assert {i["verification_status"] for i in items} <= {"owner_confirmed", "source_verified"}
    en = client.get("/api/v1/classes", params={**WEEK, "language": "en"}).json()["items"]
    assert en and all("en" in i["languages"] for i in en)


def test_search_validation(client):
    assert client.get("/api/v1/classes", params={"day": "funday"}).status_code == 422
    assert client.get("/api/v1/classes", params={"max_travel_minutes": 10}).status_code == 422
    assert (
        client.get(
            "/api/v1/classes", params={"date_from": "2026-01-01", "date_to": "2026-06-01"}
        ).status_code
        == 422
    )


def test_weekly_schedule_shows_holiday_closure(client):
    week = client.get("/api/v1/schedules/weekly", params={"week_start": "2026-12-24"}).json()
    assert week["week_start"] == "2026-12-21"
    assert len(week["days"]) == 7
    thursday = next(d for d in week["days"] if d["date"] == "2026-12-24")
    academy = [i for i in thursday["items"] if i["gym"]["slug"] == "minta-fight-academy"]
    assert academy and all(i["status"] == "cancelled" for i in academy)


def test_class_detail(client):
    first = client.get("/api/v1/classes", params=WEEK).json()["items"][0]
    detail = client.get(f"/api/v1/classes/{first['template_id']}").json()
    assert detail["title"] == first["title"]
    assert len(detail["upcoming"]) >= 3


def test_membership_optimizer_endpoint(client):
    body = {
        "usage": [
            {"gym_slug": "minta-fight-academy", "sessions_per_month": 12},
            {"gym_slug": "minta-boxing-club", "sessions_per_month": 2},
        ]
    }
    r = client.post("/api/v1/memberships/optimize", json=body).json()
    assert float(r["gyms"][0]["best"]["total_huf"]) == 30000
    assert float(r["gyms"][1]["best"]["total_huf"]) == 6000
    assert float(r["total_huf"]) == 36000


def test_plan_optimizer_endpoint(client):
    body = {
        "sports": ["kickbox", "muay thai"],
        "sessions_per_week": 4,
        "max_monthly_cost_huf": 35000,
        "min_rest_days": 1,
        "origin_lat": 47.4979,
        "origin_lng": 19.0402,
        "max_travel_minutes": 40,
    }
    variants = client.post("/api/v1/plans/optimize", json=body).json()
    assert variants and variants[0]["variant"] == "best_match"
    best = variants[0]
    assert best["sessions"] == 4
    assert float(best["monthly_cost_huf"]) <= 35000
    assert len({c["weekday"] for c in best["classes"]}) <= 6


def test_report_endpoint(client):
    r = client.post(
        "/api/v1/reports",
        json={"gym_id": 1, "category": "wrong_time", "message": "Az edzés 18:30-kor kezdődik."},
    )
    assert r.status_code == 201 and r.json()["status"] == "open"
    assert (
        client.post(
            "/api/v1/reports", json={"category": "other", "message": "hello world"}
        ).status_code
        == 422
    )
