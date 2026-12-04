from sqlalchemy import select

from app.modules.schedules.models import ClassTemplate


def test_landing_pages_only_with_content(client, db):
    idx = client.get("/api/v1/seo/index").json()
    pages = {(p["sport"], p["district"]): p for p in idx["landing_pages"]}
    assert ("boxing", None) in pages
    # every listed page has classes; districts only where a class takes place
    assert all(p["classes"] >= 1 for p in idx["landing_pages"])
    districts = {d for _, d in pages if d}
    assert districts and all(d.endswith("kerulet") for d in districts)
    # sports without classes get no landing page
    listed = {s for s, _ in pages}
    assert set(idx["sports"]) - listed
    assert {g["slug"] for g in idx["gyms"]} >= {"minta-boxing-club"}


def test_parent_sport_counts_sub_styles(client, db):
    idx = client.get("/api/v1/seo/index").json()
    pages = {(p["sport"], p["district"]): p["classes"] for p in idx["landing_pages"]}
    if ("muay-thai", None) in pages and ("kickboxing", None) in pages:
        assert pages[("kickboxing", None)] >= pages[("muay-thai", None)]


def test_deactivated_classes_drop_out(client, db):
    for t in db.scalars(select(ClassTemplate)):
        t.is_active = False
    db.commit()
    assert client.get("/api/v1/seo/index").json()["landing_pages"] == []
