import os
import time
import uuid

os.environ.setdefault("FF_JWT_SECRET", "test-secret-at-least-32-bytes-long!!")
os.environ.setdefault("FF_ADMIN_EMAILS", '["admin@example.com"]')

import jwt  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, event  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

import app.database.models  # noqa: F401, E402
from app import seed  # noqa: E402
from app.database.base import Base  # noqa: E402
from app.database.session import get_db  # noqa: E402
from app.main import app as fastapi_app  # noqa: E402


@pytest.fixture
def engine():
    # Fast, dependency-free tests on SQLite; CI additionally runs the suite against
    # PostgreSQL (FF_TEST_DATABASE_URL) to catch dialect differences.
    import os

    url = os.environ.get("FF_TEST_DATABASE_URL")
    if url:
        eng = create_engine(url)
        Base.metadata.drop_all(eng)
    else:
        eng = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
        )

        @event.listens_for(eng, "connect")
        def _fk(conn, _):
            conn.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(eng)
    yield eng
    Base.metadata.drop_all(eng)
    eng.dispose()


@pytest.fixture
def db(engine):
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    with Session() as s:
        seed.run(s)
        yield s


@pytest.fixture
def client(db):
    fastapi_app.dependency_overrides[get_db] = lambda: db
    yield TestClient(fastapi_app)
    fastapi_app.dependency_overrides.clear()


def make_token(sub: str | None = None, email: str | None = None, **overrides) -> str:
    claims = {
        "sub": sub or str(uuid.uuid4()),
        "email": email,
        "aud": "authenticated",
        "role": "authenticated",
        "exp": int(time.time()) + 3600,
        **overrides,
    }
    return jwt.encode(claims, os.environ["FF_JWT_SECRET"], algorithm="HS256")


def auth(sub: str | None = None, email: str | None = None, **overrides) -> dict:
    return {"Authorization": f"Bearer {make_token(sub, email, **overrides)}"}
