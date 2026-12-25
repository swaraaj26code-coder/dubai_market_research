"""Investor calculations: returns, simulation, recommendation, allocation and the Excel model."""

import io
import re
from decimal import Decimal as D

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app import app
from dvi import invest, stored
from dvi.evaluate import evaluate
from dvi.gates import Evidence
from dvi.idea import parse
from dvi.inputs import InputError

client = TestClient(app)
KEY = "1-e-invoicing"


@pytest.fixture(scope="module")
def ideas():
    return {k: evaluate(parse(t)) for k, t in stored.scenarios().items()}


def test_irr_on_known_flows():
    # Lend 100, get 1% a month and the 100 back after a year: 1.01^12 - 1 a year.
    assert invest.irr([D(-100), *[D(1)] * 11, D(101)]) == pytest.approx(1.01**12 - 1, abs=1e-9)
    assert invest.irr([D(-100), D(50), D(40)]) is None  # never returned
    assert invest.irr([D(-100), D(300), D(-250), D(100)]) is None  # running cash turns positive twice
    assert invest.irr([D(100), D(-50)]) is None  # nothing was invested


def test_yearly_table_adds_up_to_the_monthly_forecast(ideas):
    for e in ideas.values():
        for f in e.forecasts.values():
            years = invest.yearly(f)
            assert sum(y["free_cash"] for y in years) == pytest.approx(f.rows[-1].cumulative_cash)
            assert sum(y["ebitda"] for y in years) == pytest.approx(sum(r.ebitda for r in f.rows))
            assert years[0]["revenue"] >= years[0]["gross"] >= years[0]["contribution"]


def test_payback_is_the_month_after_the_last_shortfall(ideas):
    f = ideas[KEY].forecasts["base"]
    month = invest.payback_month(f)
    assert f.rows[month - 2].cumulative_cash < 0 <= min(r.cumulative_cash for r in f.rows[month - 1 :])
    assert invest.payback_month(ideas["2-pet-shop"].forecasts["base"]) is None


def test_simulation_repeats_and_stays_inside_the_ranges(ideas):
    e = ideas[KEY]
    runs = invest.simulate(e)
    invest._runs.cache_clear()
    assert runs == invest.simulate(e) and len(runs) == invest.RUNS
    low, high = (e.forecasts[s].rows[-1].cumulative_cash for s in ("conservative", "optimistic"))
    assert all(low <= end <= high for end, _ in runs)
    bins = invest.histogram(runs)
    assert sum(b["runs"] for b in bins) == invest.RUNS and any(0 in (b["from"], b["to"]) for b in bins)
    # More money can only lower the share of runs that run out.
    shares = [invest.lost_share(runs, D(c)) for c in (50_000, 300_000, 10**8)]
    assert shares == sorted(shares, reverse=True) and shares[-1] == invest.lost_share(runs)


def test_stored_futures_are_what_the_engine_gives_today(ideas):
    asked = [invest.question(e) for e in ideas.values()]
    today = {invest.fingerprint(q): [list(r) for r in invest.draw(*q)] for q in asked}
    assert stored.runs() == today, "run python tools/simulate.py"


def test_recommendation_never_goes_past_a_failed_gate(ideas):
    words = {k: [invest.recommend(e, c)[0] for c in e.cases] for k, e in ideas.items()}
    assert words[KEY] == ["HOLD", "HOLD", "PILOT"]
    rejected = {k for k, w in words.items() if set(w) == {"REJECT"}}
    assert rejected == {k for k, e in ideas.items() if e.forecasts["base"].rows[-1].cumulative_cash < 0}
    assert {k.split("-")[0] for k in rejected} == {"2", "3", "4", "10", "14"}
    for e in ideas.values():
        for c in e.cases:
            assert (invest.recommend(e, c)[0] == "PROCEED") == (c.verdict == "PASSED")


def test_proceed_needs_all_seven_gates():
    text = stored.scenarios()[KEY].replace('start = "2027-04"', 'start = "2027-04"\nlicensable = true')
    text = text.replace('customers = "B2B"', 'customers = "B2B"\ncapital_aed = 2000000')
    proof = Evidence(("VERIFIED",), ("MARKET_TRANSACTION",))
    done, open_ = evaluate(parse(text), proof), evaluate(parse(text))
    assert invest.recommend(done, done.cases[0])[0] == "PROCEED"
    assert invest.recommend(open_, open_.cases[0])[0] == "PILOT"


def test_every_metric_explains_itself():
    data = client.post("/api/overview", json={}).json()
    known = {c["id"] for c in data["claims"]}
    for idea in data["ideas"]:
        for key, m in idea["metrics"].items():
            assert m["label"] and m["unit"] in ("AED", "SHARE", "COUNT", "MONTH", "RATIO"), key
            assert (m.get("formula") and m.get("steps")) if m["value"] is not None else m["note"], key
            assert set(m.get("claims", [])) <= known, key
        tam = idea["metrics"]["tam"]
        assert tam["value"] is None or tam["claims"], "a market size needs a source"
    first = data["ideas"][0]["metrics"]
    assert first["tam"]["value"] == pytest.approx(292_486 * 1000 / 1.05 * 12)
    assert "year 5" in first["irr"]["steps"] and "year 5" in first["roi"]["steps"]


def test_rejecting_a_claim_removes_the_market_size_built_on_it():
    no = {"C-28": {"by": "Ana", "supported": False}}
    m = client.post("/api/overview", json={"reviews": no}).json()["ideas"][0]["metrics"]
    assert m["tam"]["value"] is None and "C-28" in m["tam"]["note"]


def test_memos_cover_every_idea_and_cite_real_claims():
    known = {c["id"]: c for c in stored.claims()}
    assert set(stored.memos()) == set(stored.scenarios())
    for key, memo in stored.memos().items():
        for claim in set(re.findall(r"C-\d{2,}", str(memo) + stored.scenarios()[key])):
            assert key in known[claim]["scenarios"], f"{key} cites {claim}"


def test_own_numbers_change_the_result_and_are_marked():
    r = client.post("/api/idea", json={"scenario": KEY, "changes": {"base.price": 700}}).json()
    price = next(i for i in r["base_inputs"] if i["name"] == "price")
    assert price["value"] == 700 and price["basis"] == "founder_input"
    assert r["cases"][-1]["recommendation"] == "REJECT"
    for path, why in (("base.magic", "no input called"), ("price", "no input called"), ("base.churn", "share")):
        bad = client.post("/api/idea", json={"scenario": KEY, "changes": {path: 5}})
        assert bad.status_code == 400 and why in bad.json()["detail"]
    with pytest.raises(InputError):
        parse(stored.scenarios()[KEY], {"other.price": D(1)})


def test_allocation_counts_money_that_runs_out_as_lost():
    r = client.post("/api/allocate", json={"amounts": {KEY: 350_000, "2-pet-shop": 150_000}}).json()
    assert r[KEY]["ends"]["base"] == {"runs_out": None, "end": pytest.approx(350_000 + 1_366_699.415)}
    assert r["2-pet-shop"]["ends"]["base"]["end"] == 0 and r["2-pet-shop"]["lost_share"] == 1
    assert client.post("/api/allocate", json={"amounts": {}}).status_code == 422
    assert client.post("/api/allocate", json={"amounts": {"none": 1}}).status_code == 400


@pytest.mark.parametrize("key", stored.scenarios())
def test_excel_model_matches_the_app(key):
    r = client.post("/api/model.xlsx", json={"scenario": key})
    assert r.status_code == 200
    book, app_says = load_workbook(io.BytesIO(r.content)), client.post("/api/idea", json={"scenario": key}).json()
    flow, total = book["Cash flow"], 0
    for row in range(4, 65):
        total += flow[f"E{row}"].value
        assert flow[f"F{row}"].value.startswith("=")
    assert total == pytest.approx(app_says["metrics"]["cash_5"]["value"])
    # Quotes come from outside pages, so nothing on that sheet may run as a formula.
    assert not any(c.data_type == "f" for r in book["Evidence"].iter_rows() for c in r)
