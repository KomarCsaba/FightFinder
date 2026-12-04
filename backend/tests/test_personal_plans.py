from sqlalchemy import select

from app.modules.schedules.models import ClassTemplate
from tests.conftest import auth

ME = auth("athlete", "athlete@example.com")
YOU = auth("someone", "someone@example.com")


def _templates(db, n=3):
    return db.scalars(
        select(ClassTemplate).order_by(ClassTemplate.weekday, ClassTemplate.start_time)
    ).all()[:n]


def test_plan_crud_conflicts_and_stats(client, db):
    plan = client.post("/api/v1/me/plans", headers=ME, json={"name": "Striking hét"}).json()
    ts = db.scalars(select(ClassTemplate).where(ClassTemplate.weekday == 0)).all()
    # two Monday classes that overlap: 18:00-19:00 boxing and 18:00-19:30 kickboxing
    a = next(t for t in ts if t.title.startswith("Ökölvívás"))
    b = next(t for t in ts if t.title == "Kickbox haladó")
    for t in (a, b):
        r = client.post(
            f"/api/v1/me/plans/{plan['id']}/items", headers=ME, json={"class_template_id": t.id}
        )
        assert r.status_code == 201
    out = r.json()
    assert out["sessions"] == 2 and out["rest_days"] == 6 and out["weekly_minutes"] == 150
    assert len(out["conflicts"]) == 1
    # idempotent add
    again = client.post(
        f"/api/v1/me/plans/{plan['id']}/items", headers=ME, json={"class_template_id": a.id}
    )
    assert again.json()["sessions"] == 2
    item = out["items"][0]["item_id"]
    out = client.delete(f"/api/v1/me/plans/{plan['id']}/items/{item}", headers=ME).json()
    assert out["sessions"] == 1 and out["conflicts"] == []


def test_plans_are_private(client):
    plan = client.post("/api/v1/me/plans", headers=ME, json={"name": "Privát"}).json()
    assert client.get("/api/v1/me/plans", headers=YOU).json() == []
    assert (
        client.patch(f"/api/v1/me/plans/{plan['id']}", headers=YOU, json={"name": "x"}).status_code
        == 404
    )
    assert client.delete(f"/api/v1/me/plans/{plan['id']}", headers=YOU).status_code == 404


def test_ical_feed_and_token_rotation(client, db):
    plan = client.post("/api/v1/me/plans", headers=ME, json={"name": "Naptár; teszt"}).json()
    for t in _templates(db, 2):
        client.post(
            f"/api/v1/me/plans/{plan['id']}/items", headers=ME, json={"class_template_id": t.id}
        )
    url = plan["calendar_url"].split("/api/v1")[1]
    r = client.get(f"/api/v1{url}")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/calendar")
    body = r.text
    assert body.startswith("BEGIN:VCALENDAR\r\n") and body.rstrip().endswith("END:VCALENDAR")
    assert body.count("BEGIN:VEVENT") >= 8  # 2 weekly classes over ~9 weeks
    assert r"X-WR-CALNAME:Naptár\; teszt" in body
    assert all(len(line.encode()) <= 75 for line in body.split("\r\n"))
    rotated = client.post(f"/api/v1/me/plans/{plan['id']}/calendar-token", headers=ME).json()
    assert rotated["calendar_url"] != plan["calendar_url"]
    assert client.get(f"/api/v1{url}").status_code == 404


def test_export_and_erasure(client):
    client.post("/api/v1/me/plans", headers=ME, json={"name": "Export"})
    data = client.get("/api/v1/me/export", headers=ME).json()
    assert (
        data["profile"]["email"] == "athlete@example.com" and data["plans"][0]["name"] == "Export"
    )
    assert client.delete("/api/v1/me", headers=ME).status_code == 204
    assert client.get("/api/v1/me/plans", headers=ME).json() == []
