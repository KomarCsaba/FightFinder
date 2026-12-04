from pathlib import Path

import pytest
from sqlalchemy import select

from app.collectors.adapters.minta_fight_academy import MintaFightAcademyAdapter
from app.collectors.fetcher import FetchError, check_url
from app.collectors.pipeline import run_source
from app.core.enums import SourceKind, VerificationStatus
from app.modules.gyms.models import Gym
from app.modules.quality.models import ChangeRequest, DataSource
from app.modules.schedules.models import ClassTemplate

FIXTURE = Path(__file__).resolve().parents[2] / "data" / "fixtures" / "minta_fight_academy.html"


def test_grid_parser_reads_fixture():
    raw = MintaFightAcademyAdapter().parse(FIXTURE.read_bytes())
    assert len(raw) == 6  # 'Zárva' cell is ignored
    assert {r.day for r in raw} == {"Hétfő", "Kedd", "Szerda", "Csütörtök", "Szombat"}


@pytest.fixture
def source(db):
    gym = db.scalar(select(Gym).where(Gym.slug == "minta-fight-academy"))
    src = DataSource(
        gym_id=gym.id,
        kind=SourceKind.HTML,
        adapter="minta_fight_academy",
        url="https://example.invalid/orarend",
        usage_permitted=True,
    )
    db.add(src)
    db.commit()
    return src


def _templates(db, source):
    return db.scalars(select(ClassTemplate).where(ClassTemplate.source_id == source.id)).all()


def test_pipeline_creates_then_detects_unchanged(db, source):
    content = FIXTURE.read_bytes()
    r = run_source(db, source, MintaFightAcademyAdapter(), content)
    assert r.status == "ok", r.errors
    assert (r.parsed, r.valid, r.created) == (6, 6, 6)
    rows = _templates(db, source)
    by_title = {t.title: t for t in rows}
    assert by_title["Kezdő Thai box"].sport.slug == "muay-thai"
    assert by_title["Kezdő Thai box"].level == "beginner"
    assert by_title["Muay Thai sparring"].training_type == "sparring"
    assert by_title["Kickbox kezdő"].sport.slug == "kickboxing"
    assert all(t.verification_status == VerificationStatus.SOURCE_VERIFIED for t in rows)

    r2 = run_source(db, source, MintaFightAcademyAdapter(), content)
    assert r2.status == "unchanged"


def test_pipeline_protects_owner_confirmed_and_queues_removals(db, source):
    adapter = MintaFightAcademyAdapter()
    run_source(db, source, adapter, FIXTURE.read_bytes())
    sparring = db.scalar(
        select(ClassTemplate).where(
            ClassTemplate.source_id == source.id, ClassTemplate.title == "Muay Thai sparring"
        )
    )
    sparring.verification_status = VerificationStatus.OWNER_CONFIRMED
    db.commit()

    changed = (
        FIXTURE.read_text(encoding="utf-8")
        .replace("10:00-11:30 Muay Thai sparring", "10:00-12:00 Muay Thai sparring")
        .replace("<p>19:30-21:00 Kickbox kezdő</p>", "")
    )
    r = run_source(db, source, adapter, changed.encode())
    assert r.status == "ok", r.errors
    db.refresh(sparring)
    assert sparring.end_time.hour == 11 and sparring.end_time.minute == 30  # not overwritten
    reqs = db.scalars(select(ChangeRequest).where(ChangeRequest.source_id == source.id)).all()
    assert sorted(cr.action for cr in reqs) == ["deactivate", "update"]
    kick = db.scalar(
        select(ClassTemplate).where(
            ClassTemplate.source_id == source.id, ClassTemplate.title == "Kickbox kezdő"
        )
    )
    assert kick.is_active and kick.verification_status == VerificationStatus.UNCERTAIN


def test_broken_scrape_is_not_applied(db, source):
    adapter = MintaFightAcademyAdapter()
    run_source(db, source, adapter, FIXTURE.read_bytes())
    r = run_source(db, source, adapter, b"<html><body>Maintenance</body></html>")
    assert r.status == "suspicious"
    assert all(t.is_active for t in _templates(db, source))


def test_unpermitted_source_is_refused(db, source):
    source.usage_permitted = False
    assert run_source(db, source, MintaFightAcademyAdapter(), b"").status == "refused"


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost/x",
        "http://127.0.0.1/",
        "http://10.0.0.5/",
        "http://169.254.169.254/latest",
        "file:///etc/passwd",
        "ftp://example.com/",
        "http://user:pw@example.com/",
        "http://[::1]/",
    ],
)
def test_ssrf_guard(url):
    with pytest.raises(FetchError):
        check_url(url)
