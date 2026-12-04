import time

from tests.conftest import auth, make_token


def test_requires_token(client):
    assert client.get("/api/v1/me").status_code == 401


def test_rejects_bad_tokens(client):
    bad = [
        make_token(exp=int(time.time()) - 10),  # expired
        make_token(aud="other"),  # wrong audience
        make_token(role="anon"),  # anonymous Supabase key
        make_token() + "x",  # tampered signature
    ]
    for tok in bad:
        assert (
            client.get("/api/v1/me", headers={"Authorization": f"Bearer {tok}"}).status_code == 401
        )


def test_first_login_provisions_user_and_admin_promotion(client):
    me = client.get("/api/v1/me", headers=auth("u-1", "athlete@example.com")).json()
    assert me["role"] == "user" and me["email"] == "athlete@example.com" and me["memberships"] == []
    admin = client.get("/api/v1/me", headers=auth("a-1", "Admin@example.com")).json()
    assert admin["role"] == "admin"


def test_role_claims_in_token_are_ignored(client):
    me = client.get(
        "/api/v1/me", headers=auth("u-2", "x@example.com", app_metadata={"role": "admin"})
    ).json()
    assert me["role"] == "user"


def test_update_and_delete_me(client):
    h = auth("u-3", "del@example.com")
    assert client.patch("/api/v1/me", json={"locale": "en"}, headers=h).json()["locale"] == "en"
    assert client.patch("/api/v1/me", json={"locale": "de"}, headers=h).status_code == 422
    assert client.delete("/api/v1/me", headers=h).status_code == 204
    # a new login re-provisions a clean profile
    assert client.get("/api/v1/me", headers=h).json()["locale"] == "hu"


def test_parallel_first_login_does_not_fail(client, db, monkeypatch):
    """Two concurrent first requests both see no user; the loser must not 500."""
    from sqlalchemy.orm import Session

    from app.modules.auth.models import User

    h = auth("racer", "racer@example.com")
    assert client.get("/api/v1/me", headers=h).status_code == 200
    real_get = Session.get
    calls = {"n": 0}

    def stale_get(self, entity, ident, **kw):
        if entity is User and calls["n"] == 0:
            calls["n"] += 1
            return None  # as if the other request had not committed yet
        return real_get(self, entity, ident, **kw)

    monkeypatch.setattr(Session, "get", stale_get)
    r = client.get("/api/v1/me", headers=h)
    assert r.status_code == 200 and r.json()["email"] == "racer@example.com"
