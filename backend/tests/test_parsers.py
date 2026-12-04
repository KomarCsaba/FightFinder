import base64
import http.server
import re
import shutil
import threading
from functools import partial
from pathlib import Path

import pytest
from sqlalchemy import select

from app.collectors.configured import ConfiguredAdapter
from app.collectors.parsers import js_page
from app.collectors.parsers.ocr import parse_image
from app.collectors.parsers.pdf import parse_pdf
from app.collectors.parsers.spreadsheet import parse_csv, parse_xlsx
from app.collectors.parsers.tabular import find_columns, parse_grid_rows, split_entries
from app.collectors.parsers.text_lines import parse_text
from app.collectors.pipeline import run_source
from app.modules.gyms.models import Gym
from app.modules.quality.models import DataSource
from app.modules.schedules.models import ClassTemplate
from tests.conftest import auth

FIX = Path(__file__).resolve().parents[2] / "data" / "fixtures"
LOC = "minta-fight-academy-erzsebetvaros"
ADMIN = auth("admin", "admin@example.com")
needs_tesseract = pytest.mark.skipif(not shutil.which("tesseract"), reason="tesseract missing")
CHROMIUM = Path("/opt/pw-browsers/chromium")


def _summary(raw):
    # OCR may read the hyphen as an en or em dash depending on the Tesseract build
    def tr(s: str) -> str:
        return re.sub("[–—]", "-", s.replace(".", ":"))[:11]

    return sorted((r.day.lower()[:3], tr(r.time_range)) for r in raw)


EXPECTED_TEXT = [
    ("csü", "19:30-21:00"),
    ("hét", "18:00-19:30"),
    ("hét", "19:30-21:00"),
    ("ked", "18:00-19:30"),
    ("sze", "18:00-19:30"),
]


def test_pdf_table():
    raw = parse_pdf((FIX / "minta_table.pdf").read_bytes())
    assert len(raw) == 7
    assert {r.day for r in raw} == {"Hétfő", "Kedd", "Szerda", "Csütörtök"}
    # time from the first column is combined with the cell text
    assert any(r.title == "19:30-21:00 Kickbox" and r.day == "Szerda" for r in raw)


def test_pdf_text_layer():
    assert _summary(parse_pdf((FIX / "minta_text.pdf").read_bytes())) == EXPECTED_TEXT


@needs_tesseract
def test_ocr_poster():
    assert _summary(parse_image((FIX / "minta_poster.png").read_bytes())) == EXPECTED_TEXT


def test_xlsx_records_with_merged_days():
    raw = parse_xlsx((FIX / "minta_schedule.xlsx").read_bytes())
    assert [(r.day, r.time_range, r.coach) for r in raw] == [
        ("Hétfő", "18:00-19:30", "Kovács Béla"),
        ("Hétfő", "19:30-21:00", "Nagy Anna"),  # blank day cell inherits
        ("Kedd", "18:00-19:30", None),
        ("Csütörtök", "19:30-21:00", "Nagy Anna"),
    ]
    assert raw[1].level_hint == "haladó"


def test_csv_cp1250_semicolon():
    raw = parse_csv((FIX / "minta_schedule.csv").read_bytes())
    assert [(r.day, r.title) for r in raw][:2] == [("Hétfő", "Muay Thai kezdő"), ("Kedd", "BJJ gi")]


def test_header_detection_and_cell_splitting():
    assert find_columns(["Nap", "Időpont", "Óra neve", "Edző"]) == {
        "day": 0,
        "time": 1,
        "title": 2,
        "coach": 3,
    }
    assert split_entries("18:00-19:00 Box 19:00-20:30 BJJ") == [
        "18:00-19:00 Box",
        "19:00-20:30 BJJ",
    ]
    rows = [["", "H", "K"], ["", "18:00-19:00 Box\n19:00-20:30 BJJ", "Zárva"]]
    assert len(parse_grid_rows(rows)) == 2


def test_text_lines_ignore_prose():
    raw = parse_text("Kedves Vendégeink!\nH: 18-19 Box\nPénteken zárva.\nK 9:00-10:00 Reggeli BJJ")
    assert [(r.day, r.time_range) for r in raw] == [
        ("H", "18-19 Box"),
        ("K", "9:00-10:00 Reggeli BJJ"),
    ]


# ---------- data-defined adapters through the full pipeline ----------


@pytest.fixture
def gym(db):
    return db.scalar(select(Gym).where(Gym.slug == "minta-fight-academy"))


def _source(db, gym, config):
    s = DataSource(
        gym_id=gym.id,
        kind="manual",
        url="https://example.invalid/x",
        config=config,
        usage_permitted=True,
    )
    db.add(s)
    db.commit()
    return s


def test_configured_xlsx_creates_verified_classes(db, gym):
    s = _source(db, gym, {"parser": "xlsx", "default_location": LOC})
    report = run_source(
        db, s, ConfiguredAdapter(s.config), content=(FIX / "minta_schedule.xlsx").read_bytes()
    )
    assert (report.status, report.created) == ("ok", 4), report.errors
    t = db.scalars(select(ClassTemplate).where(ClassTemplate.source_id == s.id)).all()
    assert {x.verification_status for x in t} == {"source_verified"}
    assert {x.coach_name for x in t} >= {"Kovács Béla", "Nagy Anna"}


@needs_tesseract
def test_ocr_results_stay_uncertain(db, gym):
    s = _source(db, gym, {"parser": "image", "default_location": LOC})
    report = run_source(
        db, s, ConfiguredAdapter(s.config), content=(FIX / "minta_poster.png").read_bytes()
    )
    assert report.created == 5, report.errors
    t = db.scalars(select(ClassTemplate).where(ClassTemplate.source_id == s.id)).all()
    assert {x.verification_status for x in t} == {"uncertain"}


def test_invalid_config_rejected():
    with pytest.raises(ValueError):
        ConfiguredAdapter({"parser": "html_grid", "ocr_lang": "eng; rm -rf /"})


@pytest.mark.skipif(not CHROMIUM.exists(), reason="no chromium")
def test_js_rendered_page(monkeypatch):
    handler = partial(http.server.SimpleHTTPRequestHandler, directory=str(FIX))
    handler.log_message = lambda *a: None
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    # the test server is on localhost, which the SSRF guard (rightly) refuses
    monkeypatch.setattr(js_page, "check_url", lambda url: None)
    monkeypatch.setattr(js_page.SafeFetcher, "allowed_by_robots", lambda self, url: True)
    monkeypatch.setenv("FF_CHROMIUM_PATH", str(CHROMIUM))
    try:
        adapter = ConfiguredAdapter(
            {
                "parser": "html_records",
                "selector": "table.schedule",
                "render_js": True,
                "wait_for": "table.schedule",
            }
        )
        html = adapter.fetch(f"http://127.0.0.1:{server.server_port}/minta_js_schedule.html")
    finally:
        server.shutdown()
    raw = adapter.parse(html)
    assert [(r.day, r.title) for r in raw] == [
        ("Hétfő", "Muay Thai kezdő"),
        ("Kedd", "BJJ gi"),
        ("Csütörtök", "MMA sparring"),
    ]


def test_js_render_blocks_private_requests(monkeypatch):
    monkeypatch.setattr(js_page.SafeFetcher, "allowed_by_robots", lambda self, url: True)
    with pytest.raises(js_page.FetchError):
        js_page.render("http://127.0.0.1:9/")


# ---------- admin source management ----------


def test_admin_source_lifecycle(client, db, gym):
    client.get("/api/v1/me", headers=ADMIN)
    assert "xlsx" in client.get("/api/v1/admin/source-adapters", headers=ADMIN).json()["parsers"]
    r = client.post(
        "/api/v1/admin/sources",
        headers=ADMIN,
        json={
            "gym_id": gym.id,
            "url": "https://example.invalid/orarend.xlsx",
            "config": {"parser": "xlsx", "default_location": LOC},
        },
    )
    assert r.status_code == 201
    src = r.json()
    assert src["kind"] == "spreadsheet" and src["usage_permitted"] is False

    bad = client.post(
        "/api/v1/admin/sources",
        headers=ADMIN,
        json={"gym_id": gym.id, "config": {"parser": "nope"}},
    )
    assert bad.status_code == 422

    # not permitted: URL preview refused, uploaded copy works
    url = f"/api/v1/admin/sources/{src['id']}/preview"
    assert client.post(url, headers=ADMIN, json={}).status_code == 409
    content = base64.b64encode((FIX / "minta_schedule.xlsx").read_bytes()).decode()
    p = client.post(url, headers=ADMIN, json={"content_base64": content}).json()
    assert p["valid"] == 4 and p["items"][0]["start_time"] == "18:00"
    # preview with a different config without saving it
    csv64 = base64.b64encode((FIX / "minta_schedule.csv").read_bytes()).decode()
    p = client.post(
        url,
        headers=ADMIN,
        json={"content_base64": csv64, "config": {"parser": "csv", "default_location": LOC}},
    ).json()
    assert p["valid"] == 3

    patch = f"/api/v1/admin/sources/{src['id']}"
    assert client.patch(patch, headers=ADMIN, json={"usage_permitted": True}).status_code == 422
    ok = client.patch(
        patch, headers=ADMIN, json={"usage_permitted": True, "notes": "ÁSZF ok, robots.txt engedi"}
    )
    assert ok.json()["usage_permitted"] is True
    # changing what is collected requires a new review
    again = client.patch(patch, headers=ADMIN, json={"config": {"parser": "csv"}})
    assert again.json()["usage_permitted"] is False and again.json()["kind"] == "csv"
