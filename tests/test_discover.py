"""The ranking of every idea, and the findings shown next to it."""

import json
import re
from decimal import Decimal as D

import pytest
from fastapi.testclient import TestClient

from app import app
from dvi import discover, stored
from dvi.check import numbers
from dvi.idea import parse

IDEAS, FINDINGS = stored.opportunities(), stored.findings()
CLAIMS = {c["id"]: c for c in stored.claims()}
CITED = re.compile(r"C-\d{2,}")


def idea(name="O-1", rating=100, claims=(), **more):
    return {
        "id": name, "dossier": None, "ratings": dict.fromkeys(discover.CRITERIA, rating),
        "evidence": dict.fromkeys(discover.CRITERIA, list(claims)), "risks": dict.fromkeys(discover.RISKS, "LOW"),
    } | more  # fmt: skip


def rank(*ideas, cards=()):
    known = [{"id": "C-1", "supported": None, "status": "VERIFIED", "evidence": []},
             {"id": "C-2", "supported": None, "status": "PARTIALLY_VERIFIED", "evidence": [{"source_id": "NEWS"}]},
             {"id": "C-3", "supported": False, "status": "UNVERIFIED", "evidence": []}]  # fmt: skip
    return discover.table(list(ideas), known, {"GOV"}, list(cards))


def card(name, word, need=50_000):
    values = {"contribution_margin": D("0.9"), "loss_share": D(0), "need": D(need)}
    return {"id": name, "metrics": {k: {"value": v} for k, v in values.items()}, "cases": [{"recommendation": word}]}


def test_weights_and_classes_are_the_ones_the_founder_set():
    assert [w for _, w in discover.CRITERIA.values()] == [20, 10, 15, 20, 10, 10, 10, 5]
    low = "Low Priority – Keep Under Observation"
    for percent, name in {
        100: "Highly Recommended", 85: "Highly Recommended", 84: "Recommended", 70: "Recommended",
        69: "Promising – Validate Further", 55: "Promising – Validate Further", 54: "Exploratory Opportunity",
        40: "Exploratory Opportunity", 39: low, 0: low,
    }.items():  # fmt: skip
        row = rank(idea(rating=percent, claims=["C-1"]))[0]
        assert (row["percent"], row["class"]) == (percent, name)


@pytest.mark.parametrize(
    ("claims", "percent", "confidence"), [([], 50, 0), (["C-3"], 50, 0), (["C-2"], 100, 50), (["C-1"], 100, 100)]
)
def test_a_rating_without_a_usable_claim_counts_for_half_at_most(claims, percent, confidence):
    row = rank(idea(claims=claims))[0]
    assert (row["percent"], row["confidence"]) == (percent, confidence)
    assert all(s["capped"] == (percent == 50) for s in row["scores"])


def test_a_forecast_replaces_the_ratings_and_a_rejected_one_limits_the_total():
    good, bad = (rank(idea(claims=["C-1"], dossier="x"), cards=[card("x", w)])[0] for w in ("PILOT", "REJECT"))
    assert good["percent"] == 100 and bad["percent"] == discover.REJECTED
    costly = rank(idea(claims=["C-1"], dossier="x"), cards=[card("x", "PILOT", need=600_000)])[0]
    assert next(s for s in costly["scores"] if s["id"] == "capital")["points"] == 0


def test_less_than_one_point_is_settled_by_the_evidence():
    weak, strong = idea("O-1", 60, ["C-2"]), idea("O-2", 60, ["C-1"])
    assert [r["id"] for r in rank(weak, strong)] == ["O-2", "O-1"]


def test_the_stored_list_is_complete():
    assert len(IDEAS) >= 100 and len({i["sector"] for i in IDEAS}) == 18 == len(FINDINGS["coverage"])
    assert {i["sector"] for i in IDEAS} == {c["sector"] for c in FINDINGS["coverage"]}
    assert len({i["id"] for i in IDEAS}) == len({i["name"] for i in IDEAS}) == len(IDEAS)
    assert sorted(i["dossier"] for i in IDEAS if i["dossier"]) == sorted(stored.scenarios())
    assert set(CITED.findall(json.dumps([IDEAS, FINDINGS]))) <= set(CLAIMS)
    for i in IDEAS:
        assert all(i[k] for k in ("customer", "need", "struggle", "earns", "dubai", "against", "reopen")), i["id"]
        assert set(i["ratings"]) == set(discover.CRITERIA) >= set(i["evidence"]), i["id"]
        assert set(i["risks"]) == set(discover.RISKS), i["id"]
        basis = i["abroad"]["basis"]
        assert basis in CLAIMS or basis in ("general knowledge", "search result, page not opened"), i["id"]


def test_the_top_ten_have_dossiers_and_the_shortlist_has_evidence_of_demand():
    client = TestClient(app)
    rows = client.post("/api/overview", json={}).json()["opportunities"]
    assert [r["rank"] for r in rows] == list(range(1, len(IDEAS) + 1)) and all(r["dossier"] for r in rows[:10])
    short = [r for r in rows if r["shortlist"]]
    assert len(short) == 20 and all(r["scores"][0]["trust"] for r in short)
    assert all(r["rank_best"] <= r["rank"] <= r["rank_worst"] for r in rows)
    for r in rows[:10]:
        memo = stored.memos()[r["dossier"]]
        assert all(memo[k] for k in ("thesis", "why_dubai", "why_now", "why_pay", "gap", "competitors", "breakers"))
        assert memo["test"]["do"] and memo["test"]["pass"]
    # Rejecting the claims behind an idea lowers its place, and the idea stays in the list.
    no = {c: {"by": "Ana", "supported": False} for s in rows[0]["scores"] for c in s["claims"]}
    after = client.post("/api/overview", json={"reviews": no}).json()["opportunities"]
    assert len(after) == len(rows) and next(r for r in after if r["id"] == rows[0]["id"])["rank"] > 1


def test_findings_say_only_what_their_claims_say():
    said = [(r["price"], r["claim"]) for p in FINDINGS["prices"] for r in p["rows"]]
    said += [(r["price"], r["claim"]) for r in FINDINGS["shared_costs"]]
    said += [(s["text"], s["claim"]) for c in FINDINGS["conflicts"] for s in c["says"] if s["claim"]]
    for text, claim in said:
        source = " ".join([CLAIMS[claim]["text"], *(e["excerpt"] for e in CLAIMS[claim]["evidence"])])
        assert numbers(text) <= numbers(source), f"{claim}: {text}"
    assert {p["idea"] for p in FINDINGS["prices"]} <= {i["id"] for i in IDEAS} | set(stored.scenarios())


def test_what_is_called_an_assumption_has_no_source_anywhere():
    names = {n for a in FINDINGS["assumptions"] for n in a["inputs"]}
    for key, text in stored.scenarios().items():
        for inputs in parse(text).scenarios.values():
            assert all(inputs[n].basis == "illustrative" for n in names & set(inputs)), key
