import json
from datetime import date, timedelta

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import select

from app.core.config import get_settings
from app.modules.auth.models import GymMember, User
from app.modules.gyms.models import Gym, GymLocation
from app.modules.notifications import webpush
from app.modules.notifications.email import MemoryBackend
from app.modules.notifications.models import Notification
from app.modules.notifications.service import deliver_pending, owner_reminders
from app.modules.schedules.models import ClassTemplate
from tests.conftest import auth

ATHLETE = auth("athlete", "athlete@example.com")
EN_ATHLETE = auth("athlete-en", "en@example.com")
OWNER = auth("owner", "owner@example.com")


@pytest.fixture(autouse=True)
def memory_mail(monkeypatch):
    monkeypatch.setattr(get_settings(), "email_backend", "memory")
    MemoryBackend.outbox = []
    yield MemoryBackend.outbox


@pytest.fixture
def setup(client, db):
    gym = db.scalar(select(Gym).where(Gym.slug == "minta-boxing-club"))
    t = db.scalars(
        select(ClassTemplate)
        .join(ClassTemplate.location)
        .where(GymLocation.gym_id == gym.id, ClassTemplate.is_active.is_(True))
    ).first()
    client.get("/api/v1/me", headers=OWNER)
    db.add(GymMember(user_id="owner", gym_id=gym.id))
    client.patch("/api/v1/me", headers=EN_ATHLETE, json={"locale": "en"})
    for h in (ATHLETE, EN_ATHLETE, OWNER):
        plan = client.post("/api/v1/me/plans", headers=h, json={"name": "Hét"}).json()
        r = client.post(
            f"/api/v1/me/plans/{plan['id']}/items", headers=h, json={"class_template_id": t.id}
        )
        assert r.status_code == 201
    db.commit()
    return gym, t


def _next(wd: int) -> date:
    d = date.today() + timedelta(days=1)
    while d.weekday() != wd:
        d += timedelta(days=1)
    return d


def test_cancellation_notifies_subscribers_in_their_language(client, db, setup, memory_mail):
    gym, t = setup
    on = _next(t.weekday)
    body = {"date": on.isoformat(), "kind": "cancelled", "reason": "verseny"}
    assert client.post(f"/api/v1/owner/classes/{t.id}/exceptions", headers=OWNER, json=body)

    hu = client.get("/api/v1/me/notifications", headers=ATHLETE).json()
    en = client.get("/api/v1/me/notifications", headers=EN_ATHLETE).json()
    assert hu["unread"] == 1 and hu["items"][0]["title"].startswith("Elmarad")
    assert "verseny" in hu["items"][0]["body"]
    assert en["items"][0]["title"].startswith("Cancelled")
    assert en["items"][0]["url"].endswith(f"/en/gyms/{gym.slug}")
    # the owner who made the change is not notified about it
    assert client.get("/api/v1/me/notifications", headers=OWNER).json()["unread"] == 0
    # delivered in-process (no broker) through the e-mail backend
    assert sorted(m.to for m in memory_mail) == ["athlete@example.com", "en@example.com"]

    # saving the same exception again does not notify twice
    client.post(f"/api/v1/owner/classes/{t.id}/exceptions", headers=OWNER, json=body)
    assert client.get("/api/v1/me/notifications", headers=ATHLETE).json()["unread"] == 1

    nid = hu["items"][0]["id"]
    assert (
        client.post(f"/api/v1/me/notifications/{nid}/read", headers=EN_ATHLETE).status_code == 404
    )
    assert client.post(f"/api/v1/me/notifications/{nid}/read", headers=ATHLETE).status_code == 204
    assert client.get("/api/v1/me/notifications", headers=ATHLETE).json()["unread"] == 0


def test_time_change_and_removal(client, db, setup):
    _, t = setup
    r = client.patch(f"/api/v1/owner/classes/{t.id}", headers=OWNER, json={"start_time": "06:30"})
    assert r.status_code == 200
    items = client.get("/api/v1/me/notifications", headers=ATHLETE).json()["items"]
    assert items[0]["title"].startswith("Órarendváltozás") and "06:30" in items[0]["body"]
    # confirming without changes does not notify
    client.patch(f"/api/v1/owner/classes/{t.id}", headers=OWNER, json={"notes": "x"})
    assert len(client.get("/api/v1/me/notifications", headers=ATHLETE).json()["items"]) == 1
    client.delete(f"/api/v1/owner/classes/{t.id}", headers=OWNER)
    items = client.get("/api/v1/me/notifications", headers=ATHLETE).json()["items"]
    assert items[0]["title"].startswith("Megszűnt")


def test_closure_and_preferences(client, db, setup, memory_mail):
    gym, t = setup
    s = client.put(
        "/api/v1/me/notification-settings", headers=ATHLETE, json={"email_enabled": False}
    ).json()
    assert s == {**s, "email_enabled": False, "push_enabled": True, "push_available": False}
    start = date.today() + timedelta(days=3)
    r = client.post(
        f"/api/v1/owner/gyms/{gym.id}/closures",
        headers=OWNER,
        json={
            "location_id": t.location_id,
            "start_date": start.isoformat(),
            "end_date": (start + timedelta(days=7)).isoformat(),
            "reason": "nyári szünet",
        },
    )
    assert r.status_code == 201
    n = client.get("/api/v1/me/notifications", headers=ATHLETE).json()["items"][0]
    assert n["title"].startswith("Zárva") and "nyári szünet" in n["body"]
    # in-app only for the athlete who turned e-mail off
    assert [m.to for m in memory_mail] == ["en@example.com"]
    client.post("/api/v1/me/notifications/read-all", headers=ATHLETE)
    assert client.get("/api/v1/me/notifications", headers=ATHLETE).json()["unread"] == 0


def test_owner_weekly_reminder_once_per_week(client, db, setup):
    gym, t = setup
    t.verification_status = "needs_refresh"
    db.commit()
    today = date(2026, 12, 7)
    assert owner_reminders(db, today) >= 1
    assert owner_reminders(db, today + timedelta(days=1)) == 0  # same ISO week
    n = db.scalar(select(Notification).where(Notification.user_id == "owner"))
    assert n.kind == "owner_reminder" and n.url.endswith(f"/owner/{gym.id}")


# ---------- Web Push ----------


def _decrypt(body: bytes, ua_private: ec.EllipticCurvePrivateKey, auth_secret: bytes) -> bytes:
    """Receiver side of RFC 8291, as a browser would do it."""
    salt, idlen = body[:16], body[20]
    as_public = body[21 : 21 + idlen]
    ua_public = webpush._public_bytes(ua_private.public_key())
    as_key = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), as_public)
    shared = ua_private.exchange(ec.ECDH(), as_key)
    cek, nonce = webpush.derive_keys(shared, auth_secret, ua_public, as_public, salt)
    plain = AESGCM(cek).decrypt(nonce, body[21 + idlen :], None)
    assert plain.endswith(b"\x02")
    return plain[:-1]


def test_webpush_encrypts_per_rfc8291_and_signs_vapid(monkeypatch, client, db, setup):
    import jwt

    priv = webpush.generate_private_key_b64()
    monkeypatch.setattr(get_settings(), "vapid_private_key", priv)
    monkeypatch.setattr(get_settings(), "vapid_subject", "mailto:ops@example.com")
    pub = client.get("/api/v1/push/public-key").json()["public_key"]

    ua_private = ec.generate_private_key(ec.SECP256R1())
    auth_secret = b"0123456789abcdef"
    sub = {
        "endpoint": "https://push.example.com/send/abc",
        "keys": {
            "p256dh": webpush.b64u_encode(webpush._public_bytes(ua_private.public_key())),
            "auth": webpush.b64u_encode(auth_secret),
        },
    }
    assert (
        client.post("/api/v1/me/push-subscriptions", headers=ATHLETE, json=sub).status_code == 204
    )
    gone = {**sub, "endpoint": "https://push.example.com/send/gone"}
    client.post("/api/v1/me/push-subscriptions", headers=ATHLETE, json=gone)
    assert (
        client.get("/api/v1/me/notification-settings", headers=ATHLETE).json()["push_devices"] == 2
    )

    captured = []

    def handler(req: httpx.Request) -> httpx.Response:
        captured.append(req)
        return httpx.Response(410 if req.url.path.endswith("gone") else 201)

    transport = httpx.MockTransport(handler)
    real_send = webpush.send
    monkeypatch.setattr(
        webpush,
        "send",
        lambda *a, **k: real_send(*a, client=httpx.Client(transport=transport), **k),
    )
    monkeypatch.setattr(get_settings(), "redis_url", None)

    _, t = setup
    client.delete(f"/api/v1/owner/classes/{t.id}", headers=OWNER)

    ok = [r for r in captured if r.url.path.endswith("abc")]
    assert len(ok) == 1
    req = ok[0]
    assert req.headers["content-encoding"] == "aes128gcm"
    scheme, rest = req.headers["authorization"].split(" ", 1)
    parts = dict(p.strip().split("=", 1) for p in rest.split(","))
    assert scheme == "vapid" and parts["k"] == pub
    vapid_pub = ec.EllipticCurvePublicKey.from_encoded_point(
        ec.SECP256R1(), webpush.b64u_decode(pub)
    )
    claims = jwt.decode(
        parts["t"], vapid_pub, algorithms=["ES256"], audience="https://push.example.com"
    )
    assert claims["sub"] == "mailto:ops@example.com"
    payload = json.loads(_decrypt(req.content, ua_private, auth_secret))
    assert payload["title"].startswith("Megszűnt") and payload["url"]
    # expired subscription removed
    assert (
        client.get("/api/v1/me/notification-settings", headers=ATHLETE).json()["push_devices"] == 1
    )


def test_delivery_is_idempotent(db, client, setup):
    _, t = setup
    db.add(Notification(user_id="athlete", kind="x", title="t", body="b", dedupe_key="k", data={}))
    db.commit()
    assert deliver_pending(db) == 1
    assert deliver_pending(db) == 0
    assert db.get(User, "athlete")


def test_worker_picks_only_permitted_due_sources(db):
    from datetime import datetime

    from app.core.timeutil import BUDAPEST
    from app.modules.quality.models import DataSource
    from app.worker import due_source_ids

    gym = db.scalar(select(Gym))
    now = datetime.now(BUDAPEST)
    ok = DataSource(
        gym_id=gym.id, kind="html", url="https://x.example/a", adapter="a", usage_permitted=True
    )
    fresh = DataSource(
        gym_id=gym.id,
        kind="html",
        url="https://x.example/b",
        adapter="a",
        usage_permitted=True,
        last_fetched_at=now - timedelta(hours=2),
    )
    unreviewed = DataSource(gym_id=gym.id, kind="html", url="https://x.example/c", adapter="a")
    db.add_all([ok, fresh, unreviewed])
    db.commit()
    assert due_source_ids(db, now) == [ok.id]
