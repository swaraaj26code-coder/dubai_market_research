"""The web app, with the stored research."""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from app import app
from dvi import stored, web
from dvi.idea import parse
from dvi.inputs import InputError

client = TestClient(app)
ALL = [c["id"] for c in stored.claims()]
KEY = "1-e-invoicing"


def yes(ids=ALL):
    return {i: {"by": "Ana", "supported": True} for i in ids}


def test_page_and_overview():
    page = client.get("/")
    assert page.status_code == 200 and "/static/app.js" in page.text
    for name in ("app.js", "ui.js", "charts.js", "app.css", "inter.woff2", "serif.woff2"):
        r = client.get(f"/static/{name}")
        assert r.status_code == 200 and "innerHTML" not in r.text  # outside text is never inserted as HTML
    data = client.post("/api/overview", json={}).json()
    assert len(data["ideas"]) == len(stored.scenarios()) and len(data["claims"]) == len(ALL)
    assert data["inr_per_aed"] == 26 and len(data["opportunities"]) == len(stored.opportunities())
    assert [c["capital"] for c in data["ideas"][0]["cases"]] == [50_000, 150_000, 500_000]
    assert not any(c["criticality"] == "CRITICAL" and c["status"] == "VERIFIED" for c in data["claims"])


@pytest.mark.parametrize("key", stored.scenarios())
def test_every_scenario_gives_an_analysis_without_a_reachability_warning(key):
    r = client.post("/api/idea", json={"scenario": key})
    assert r.status_code == 200, r.text
    assert r.json()["cases"] and r.json()["warnings"] == []


def test_checks_and_capital_change_the_result():
    before = client.post("/api/idea", json={"scenario": KEY}).json()
    after = client.post("/api/idea", json={"scenario": KEY, "reviews": yes(), "capital": 700000}).json()
    assert "licence_setup (C-10)" in before["weak"] and "licence_setup (C-10)" not in after["weak"]
    assert [c["capital"] for c in after["cases"]] == [700_000]
    assert after["metrics"]["confidence"]["value"] > before["metrics"]["confidence"]["value"]
    no = client.post("/api/overview", json={"reviews": {"C-01": {"by": "Ana", "supported": False}}}).json()
    assert next(c for c in no["claims"] if c["id"] == "C-01")["status"] == "UNVERIFIED"


def test_second_hand_news_of_payments_never_opens_the_demand_gate():
    for reviews in ({}, yes()):
        r = client.post("/api/idea", json={"scenario": "4-services-marketplace", "reviews": reviews}).json()
        assert next(g for g in r["cases"][0]["gates"] if g["id"] == "RG-3")["outcome"] == "NEEDS_REVIEW"


@pytest.mark.parametrize(("old", "new", "why"), [
    ('claim = "C-15"', 'claim = "C-999"', "there is no claim C-999"),
    ('claim = "C-15"', 'claim = "C-08"', "wrong or out of date"),
    ("licence_setup = { value = 12500", "licence_setup = { value = 9000", "says 12500"),
    ('model = "subscription"', 'model = "magic"', "unknown model"),
])  # fmt: skip
def test_evidence_inputs_must_match_their_claim(old, new, why):
    text = stored.scenarios()[KEY]
    assert old in text
    claims = [c for c in web.checked_claims(web.Checks()) if KEY in c["scenarios"]]
    with pytest.raises(InputError, match=why):
        web.weak_inputs(parse(text.replace(old, new)), claims)


def test_bad_requests_are_refused():
    assert client.post("/api/idea", json={"scenario": "none"}).status_code == 400
    assert client.post("/api/overview", json={"capital": -1}).status_code == 422


def test_app_still_works_when_the_research_gets_old(monkeypatch):
    class Later(date):
        @classmethod
        def today(cls):
            return cls(2027, 6, 1)

    monkeypatch.setattr(web, "date", Later)
    data = client.post("/api/overview", json={"reviews": yes()}).json()
    assert next(c for c in data["claims"] if c["id"] == "C-01")["status"] == "OUTDATED"
