from datetime import date, timedelta

import pytest
from sqlalchemy import select

from app.core.enums import VerificationStatus
from app.modules.auth.models import AuditLog
from app.modules.gyms.models import Gym, GymLocation
from app.modules.quality.models import ChangeRequest
from app.modules.schedules.models import ClassTemplate
from tests.conftest import auth

ADMIN = auth("admin", "admin@example.com")
OWNER = auth("owner", "owner@example.com")
OTHER = auth("other", "other@example.com")


def next_weekday(wd: int) -> date:
    d = date.today() + timedelta(days=1)
    while d.weekday() != wd:
        d += timedelta(days=1)
    return d


@pytest.fixture
def gym(db):
    return db.scalar(select(Gym).where(Gym.slug == "minta-boxing-club"))


@pytest.fixture
def owned(client, db, gym):
    """Full claim flow: owner requests, admin approves."""
    client.get("/api/v1/me", headers=ADMIN)
    r = client.post(
        "/api/v1/gym-claims",
        headers=OWNER,
        json={"gym_id": gym.id, "message": "I am the head coach and owner."},
    )
    assert r.status_code == 201
    assert (
        client.post(
            "/api/v1/gym-claims",
            headers=OWNER,
            json={"gym_id": gym.id, "message": "again, second time"},
        ).status_code
        == 409
    )
    # only admins review claims
    assert (
        client.post(f"/api/v1/admin/claims/{r.json()['id']}/approve", headers=OWNER).status_code
        == 403
    )
    assert (
        client.get("/api/v1/admin/claims", headers=ADMIN).json()[0]["user_email"]
        == "owner@example.com"
    )
    assert (
        client.post(f"/api/v1/admin/claims/{r.json()['id']}/approve", headers=ADMIN).status_code
        == 204
    )
    me = client.get("/api/v1/me", headers=OWNER).json()
    assert me["memberships"][0]["gym_slug"] == "minta-boxing-club"
    return gym


def test_non_members_cannot_see_or_edit(client, owned, db):
    assert client.get(f"/api/v1/owner/gyms/{owned.id}", headers=OTHER).status_code == 404
    other_gym = db.scalar(select(Gym).where(Gym.slug == "minta-dojo"))
    assert client.get(f"/api/v1/owner/gyms/{other_gym.id}", headers=OWNER).status_code == 404
    t = db.scalar(
        select(ClassTemplate).join(ClassTemplate.location).where(GymLocation.gym_id == other_gym.id)
    )
    assert (
        client.patch(
            f"/api/v1/owner/classes/{t.id}", headers=OWNER, json={"title": "x"}
        ).status_code
        == 404
    )


def test_owner_dashboard_and_class_edit(client, owned, db):
    dash = client.get(f"/api/v1/owner/gyms/{owned.id}", headers=OWNER).json()
    assert dash["stats"]["weekly_classes"] == 4
    cls = dash["classes"][0]
    r = client.patch(
        f"/api/v1/owner/classes/{cls['id']}",
        headers=OWNER,
        json={"start_time": "18:30", "end_time": "19:45", "coach_name": "Új Edző"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["verification_status"] == "owner_confirmed"
    assert r.json()["start_time"] == "18:30:00"
    bad = client.patch(
        f"/api/v1/owner/classes/{cls['id']}", headers=OWNER, json={"end_time": "17:00"}
    )
    assert bad.status_code == 422
    log = db.scalars(select(AuditLog).where(AuditLog.action == "class.update")).all()
    assert log and log[0].actor_id == "owner"


def test_owner_creates_class_and_validates_location(client, owned, db):
    loc = owned.locations[0]
    body = {
        "location_id": loc.id,
        "sport_slug": "boxing",
        "title": "Női boksz",
        "weekday": 6,
        "start_time": "10:00",
        "end_time": "11:00",
        "level": "beginner",
        "languages": ["hu", "en"],
    }
    r = client.post(f"/api/v1/owner/gyms/{owned.id}/classes", headers=OWNER, json=body)
    assert r.status_code == 201, r.text
    found = client.get("/api/v1/classes", params={"gym": owned.slug, "day": "sunday"}).json()[
        "items"
    ]
    assert any(i["title"] == "Női boksz" for i in found)
    foreign = db.scalar(select(GymLocation).where(GymLocation.gym_id != owned.id))
    assert (
        client.post(
            f"/api/v1/owner/gyms/{owned.id}/classes",
            headers=OWNER,
            json={**body, "location_id": foreign.id},
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"/api/v1/owner/gyms/{owned.id}/classes",
            headers=OWNER,
            json={**body, "sport_slug": "golf"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"/api/v1/owner/gyms/{owned.id}/classes",
            headers=OWNER,
            json={**body, "end_time": "09:00"},
        ).status_code
        == 422
    )


def test_cancellation_shows_in_public_search(client, owned):
    dash = client.get(f"/api/v1/owner/gyms/{owned.id}", headers=OWNER).json()
    cls = dash["classes"][0]
    day = next_weekday(cls["weekday"])
    wrong_day = day + timedelta(days=1)
    assert (
        client.post(
            f"/api/v1/owner/classes/{cls['id']}/exceptions",
            headers=OWNER,
            json={"date": wrong_day.isoformat(), "kind": "cancelled"},
        ).status_code
        == 422
    )
    r = client.post(
        f"/api/v1/owner/classes/{cls['id']}/exceptions",
        headers=OWNER,
        json={"date": day.isoformat(), "kind": "cancelled", "reason": "Verseny"},
    )
    assert r.status_code == 201
    items = client.get(
        "/api/v1/classes",
        params={
            "gym": owned.slug,
            "date_from": day.isoformat(),
            "date_to": day.isoformat(),
            "include_cancelled": True,
        },
    ).json()["items"]
    hit = next(i for i in items if i["template_id"] == cls["id"])
    assert hit["status"] == "cancelled" and hit["note"] == "Verseny"
    # by default cancelled sessions are hidden from search
    items = client.get(
        "/api/v1/classes",
        params={"gym": owned.slug, "date_from": day.isoformat(), "date_to": day.isoformat()},
    ).json()["items"]
    assert cls["id"] not in {i["template_id"] for i in items}
    assert (
        client.delete(f"/api/v1/owner/exceptions/{r.json()['id']}", headers=OWNER).status_code
        == 204
    )


def test_closure_and_plans(client, owned):
    loc = owned.locations[0]
    start = date.today() + timedelta(days=30)
    r = client.post(
        f"/api/v1/owner/gyms/{owned.id}/closures",
        headers=OWNER,
        json={
            "location_id": loc.id,
            "start_date": start.isoformat(),
            "end_date": (start + timedelta(days=200)).isoformat(),
        },
    )
    assert r.status_code == 422  # too long
    r = client.post(
        f"/api/v1/owner/gyms/{owned.id}/closures",
        headers=OWNER,
        json={
            "location_id": loc.id,
            "start_date": start.isoformat(),
            "end_date": (start + timedelta(days=7)).isoformat(),
        },
    )
    assert r.status_code == 201
    assert (
        client.post(
            f"/api/v1/owner/gyms/{owned.id}/plans",
            headers=OWNER,
            json={"name": "5 alkalmas", "kind": "pass", "price_huf": 13000},
        ).status_code
        == 422
    )
    p = client.post(
        f"/api/v1/owner/gyms/{owned.id}/plans",
        headers=OWNER,
        json={
            "name": "5 alkalmas",
            "kind": "pass",
            "price_huf": 13000,
            "sessions": 5,
            "validity_days": 30,
        },
    )
    assert p.status_code == 201
    best = client.post(
        "/api/v1/memberships/optimize",
        json={"usage": [{"gym_slug": owned.slug, "sessions_per_month": 5}]},
    ).json()
    assert float(best["total_huf"]) == 13000


def test_owner_confirmed_data_is_protected_then_moderated(client, owned, db):
    """A scraper proposes a change to owner-confirmed data -> moderator decides."""
    t = db.scalar(
        select(ClassTemplate).join(ClassTemplate.location).where(GymLocation.gym_id == owned.id)
    )
    client.post(f"/api/v1/owner/classes/{t.id}/confirm", headers=OWNER)
    cr = ChangeRequest(
        gym_id=owned.id,
        action="update",
        class_template_id=t.id,
        payload={"end_time": "19:30", "title": "Ökölvívás haladó"},
        reason="source differs",
    )
    db.add(cr)
    db.commit()
    mod = auth("mod", "mod@example.com")
    client.get("/api/v1/me", headers=mod)
    assert client.get("/api/v1/admin/change-requests", headers=mod).status_code == 403
    client.patch("/api/v1/admin/users/mod/role", headers=ADMIN, json={"role": "moderator"})
    queue = client.get("/api/v1/admin/change-requests", headers=mod).json()
    assert queue[0]["payload"]["title"] == "Ökölvívás haladó"
    assert queue[0]["current"]["title"] == t.title
    assert client.get("/api/v1/admin/claims", headers=mod).status_code == 403  # admin only
    r = client.post(f"/api/v1/admin/change-requests/{cr.id}/approve", headers=mod)
    assert r.status_code == 200 and r.json()["status"] == "approved"
    db.refresh(t)
    assert t.title == "Ökölvívás haladó" and t.end_time.minute == 30
    assert (
        client.post(f"/api/v1/admin/change-requests/{cr.id}/approve", headers=mod).status_code
        == 409
    )


def test_reject_deactivation_restores_trust(client, db, gym):
    t = db.scalar(
        select(ClassTemplate).join(ClassTemplate.location).where(GymLocation.gym_id == gym.id)
    )
    t.verification_status = VerificationStatus.UNCERTAIN
    cr = ChangeRequest(gym_id=gym.id, action="deactivate", class_template_id=t.id, payload={})
    db.add(cr)
    db.commit()
    client.get("/api/v1/me", headers=ADMIN)
    assert (
        client.post(f"/api/v1/admin/change-requests/{cr.id}/reject", headers=ADMIN).status_code
        == 200
    )
    db.refresh(t)
    assert t.is_active and t.verification_status == VerificationStatus.SOURCE_VERIFIED


def test_reports_stats_users_audit(client, db, gym):
    client.get("/api/v1/me", headers=ADMIN)
    client.post(
        "/api/v1/reports",
        json={
            "gym_id": gym.id,
            "category": "closed",
            "message": "Bezárt a terem.",
            "contact_email": "a@b.hu",
        },
    )
    reports = client.get("/api/v1/admin/reports", headers=ADMIN).json()
    assert reports and "contact_email" not in reports[0]
    r = client.post(
        f"/api/v1/admin/reports/{reports[0]['id']}", headers=ADMIN, json={"status": "resolved"}
    )
    assert r.json()["status"] == "resolved"
    stats = client.get("/api/v1/admin/stats", headers=ADMIN).json()
    assert stats["gyms"] == 6 and stats["open_reports"] == 0
    assert (
        client.patch(
            "/api/v1/admin/users/admin/role", headers=ADMIN, json={"role": "user"}
        ).status_code
        == 409
    )
    assert (
        client.get("/api/v1/admin/audit-logs", headers=ADMIN).json()[0]["action"]
        == "report.resolved"
    )
    assert client.get("/api/v1/admin/audit-logs", headers=OTHER).status_code == 403


def test_sources_admin(client, db):
    client.get("/api/v1/me", headers=ADMIN)
    sources = client.get("/api/v1/admin/sources", headers=ADMIN).json()
    assert len(sources) == 6
    r = client.patch(
        f"/api/v1/admin/sources/{sources[0]['id']}", headers=ADMIN, json={"is_active": False}
    )
    assert r.json()["is_active"] is False
    # sample sources have no adapter
    assert (
        client.post(f"/api/v1/admin/sources/{sources[0]['id']}/run", headers=ADMIN).status_code
        == 422
    )
