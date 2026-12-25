"""Input checks, gates, scoring rules and the report."""

import re
from dataclasses import FrozenInstanceError
from decimal import Decimal as D

import pytest
from conftest import ROOT

from dvi.cli import main
from dvi.evaluate import evaluate
from dvi.gates import GATES, Evidence, GateResult, Risk, risk_class, verdict
from dvi.idea import parse
from dvi.inputs import InputError
from dvi.report import render
from dvi.scoring import demand_points, points, total

TEXT = (ROOT / "examples" / "online-shop.toml").read_text("utf-8")
STRONG = Evidence(("VERIFIED",) * 3, ("MARKET_TRANSACTION",))


def edit(old, new):
    assert TEXT.count(old) >= 1
    return TEXT.replace(old, new, 1)


def outcome(case, gate):
    return next(g for g in case.gates if g.gate_id == gate).outcome


# A business that should pass: high volume, cheap acquisition.
GOOD = TEXT
for old, new in [
    ("cac                 = { value = 120,", "cac                 = { value = 20,"),
    ("cac                 = { value = 150,", "cac                 = { value = 25,"),
    ("cac                 = { value = 90,", "cac                 = { value = 15,"),
    ("reachable_volume    = { value = 1500,", "reachable_volume    = { value = 6000,"),
    ("# capital_aed = 150000", "capital_aed = 500000"), ("# licensable = true", "licensable = true"),
]:  # fmt: skip
    assert GOOD.count(old) == 1, old
    GOOD = GOOD.replace(old, new)


def test_gt01_unattractive_business_is_rejected_on_volume(shop):
    e = evaluate(shop, STRONG)
    for case in e.cases:
        assert case.verdict == "REJECTED"
        assert outcome(case, "RG-4") == "FAIL"
        assert outcome(case, "RG-5") == "PASS"  # still earns AED 6.88 a sale, which is what makes it look fine
    assert "5,085" in render(e)


def test_good_business_passes_with_evidence_and_not_without():
    assert evaluate(parse(GOOD), STRONG).cases[0].verdict == "PASSED"
    assert evaluate(parse(GOOD)).cases[0].verdict == "NEEDS_REVIEW"


def test_gt02_unlicensable_is_rejected_and_unknown_needs_review():
    no = evaluate(parse(GOOD.replace("licensable = true", "licensable = false")), STRONG).cases[0]
    unknown = evaluate(parse(GOOD.replace("licensable = true", "")), STRONG).cases[0]
    assert (no.verdict, outcome(no, "RG-1")) == ("REJECTED", "FAIL")
    assert (unknown.verdict, outcome(unknown, "RG-1")) == ("NEEDS_REVIEW", "NEEDS_REVIEW")


def test_gt03_high_score_cannot_buy_past_an_unverified_claim():
    case = evaluate(parse(GOOD), Evidence(("VERIFIED", "UNVERIFIED"), ("OWN_TRANSACTION",))).cases[0]
    assert case.score is not None
    assert case.verdict == "NEEDS_REVIEW"
    contradicted = evaluate(parse(GOOD), Evidence(("VERIFIED", "CONTRADICTED"), ("OWN_TRANSACTION",))).cases[0]
    assert contradicted.verdict == "REJECTED"


@pytest.mark.parametrize("signal", ["COMPLAINT", "SEARCH_INTEREST", "STATED_INTENT"])
def test_only_payment_counts_as_demand(signal):
    assert outcome(evaluate(parse(GOOD), Evidence(("VERIFIED",), (signal,))).cases[0], "RG-3") == "NEEDS_REVIEW"


def test_missing_gate_is_never_a_pass():
    results = [GateResult(g, "PASS", "") for g in GATES]
    assert verdict(results) == "PASSED"
    assert verdict(results[:-1]) == "NEEDS_REVIEW"
    assert verdict([]) == "NEEDS_REVIEW"


def test_capital_decides_gates_6_and_7():
    poor = evaluate(parse(GOOD.replace("capital_aed = 500000", "capital_aed = 50000")), STRONG).cases[0]
    assert (outcome(poor, "RG-6"), outcome(poor, "RG-7"), poor.risk[0]) == ("FAIL", "FAIL", "HIGH")


def test_unknown_capital_gives_three_labelled_cases(shop):
    e = evaluate(shop)
    assert [(c.capital, c.supplied) for c in e.cases] == [(50_000, False), (150_000, False), (500_000, False)]
    assert "They are not about you" in render(e)


def test_risk_class():
    e = evaluate(parse(GOOD), STRONG)
    assert risk_class(e.stressed, D(10**9), [])[0] == "LOW"
    bare = Risk("market", "x", "judgement", " ", "me", "x", "x", critical=True)
    assert risk_class(e.stressed, D(10**9), [bare])[0] == "HIGH"


@pytest.mark.parametrize(
    ("signals", "expected"),
    [(("COMPLAINT",), 25), (("SEARCH_INTEREST",), 35), (("STATED_INTENT",), 50), (("MARKET_TRANSACTION",), 75),
     (("OWN_TRANSACTION",), 100), (("COMPLAINT", "STATED_INTENT"), 50), ((), None)],
)  # fmt: skip
def test_demand_score_is_capped_by_the_strongest_signal(signals, expected):
    assert demand_points(D(50), signals) == expected


def test_points_are_linear_and_bounded():
    assert points("capital_efficiency", D("0.6")) == 50
    assert points("unit_economics", D("0.05")) == 0
    assert points("acquisition", D(1)) == 100
    with pytest.raises(ValueError):
        total({}, {"verified_demand": D(1)})


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ('price               = { value = 210,  unit = "AED incl. VAT"',
         'price = { value = 210,  unit = "AED"', "price: unit is 'AED'"),
        ("unit_cost           = { value = 90,", "unit_kost           = { value = 90,", "unknown input: unit_kost"),
        ("packaging           = { value = 4, ", "packaging           = { value = -4, ", "cannot be negative"),
        ("return_rate         = { value = 0.05,", "return_rate         = { value = 5,", "between 0 and 1"),
        ("return_rate         = { value = 0.05,", "return_rate         = { value = nan,", "finite"),
        (', note = "sells only to consumers, which is outside the mandate"', "", "zero cost needs a note"),
        ('packaging           = { value = 4,    unit = "AED",    basis = "illustrative"',
         'packaging           = { value = 4,    unit = "AED",    basis = "evidence"', "needs a claim ID"),
        ('packaging           = { value = 4,    unit = "AED",    basis = "illustrative"',
         'packaging           = { value = 4,    unit = "AED",    basis = "guess"', "basis is 'guess'"),
        ('start = "2027-01"', 'start = "2027-13"', "2027-01"),
        ("[ratings]", "[rating]", "unknown section"),
        ("unmet_demand = 30", "unmet_demand = 130", "from 0 to 100"),
        ('customers = "B2C"', 'custmers = "B2C"', "unknown profile field"),
        ('stress = "S-2"', 'stress = "S-9"', "unknown stress test"),
    ],
)  # fmt: skip
def test_bad_input_is_refused(old, new, message):
    with pytest.raises(InputError, match=re.escape(message)):
        parse(edit(old, new))


def test_each_scenario_must_state_its_own_drivers():
    with pytest.raises(InputError, match="conservative scenario must state its own: volume"):
        parse(edit('volume              = { value = 900,  unit = "count", basis = "illustrative" }', ""))


def test_profile_cannot_be_changed(shop):
    with pytest.raises(FrozenInstanceError):
        shop.profile.capital_aed = D(1)


def test_report_is_honest_about_its_basis(shop):
    text = render(evaluate(shop))
    for phrase in (
        "illustrative",
        "Not assessed: market",
        "No total is given",
        "vat_lookback_months",
        "No critical claims are recorded",
    ):
        assert phrase in text
    assert "probability" not in text.lower()


def test_same_input_same_report(shop):
    assert render(evaluate(shop)) == render(evaluate(shop))


@pytest.mark.parametrize("model", ["subscription", "marketplace"])
def test_other_models_run_end_to_end(model):
    from dvi.inputs import COMMON, DRIVERS, MODEL_INPUTS

    given = {"price": "105", "volume": "20", "churn": "0.05", "cac": "150", "variable_cost": "20", "gmv": "400000",
             "take_rate": "0.15", "refund_rate": "0.03", "payment_fee_rate": "0.025", "acquisition": "8000",
             "platform_costs": "3000", "staff": "9000", "reachable_volume": "900000", "ramp_months": "6",
             "equipment_life_months": "36"}  # fmt: skip
    line = lambda n, u: f'{n} = {{ value = {given.get(n, "0")}, unit = "{u}", basis = "illustrative", note = "test" }}'  # noqa: E731
    units = COMMON | MODEL_INPUTS[model]
    text = f'name = "x"\nmodel = "{model}"\nstart = "2027-03"\n[inputs.base]\n' + "\n".join(
        line(*i) for i in units.items()
    )
    for s in ("conservative", "optimistic"):
        text += f"\n[inputs.{s}]\n" + "\n".join(line(d, units[d]) for d in DRIVERS[model])
    e = evaluate(parse(text), STRONG)
    assert len(e.stressed) == 7
    assert all(x < e.stress_ebitda["BASE"] for s, x in e.stress_ebitda.items() if s != "BASE")
    assert "## Gates" in render(e)
    if model == "marketplace":
        assert e.cases[0].scores["acquisition"] is None  # cannot be derived, so it is missing rather than zero


def test_command_line(tmp_path, capsys):
    idea = str(ROOT / "examples" / "online-shop.toml")
    assert main(["evaluate", idea, "--out", str(tmp_path / "r" / "report.md")]) == 0
    assert "Verdict" in (tmp_path / "r" / "report.md").read_text("utf-8")
    assert main(["evaluate", str(tmp_path / "none.toml")]) == 1
    assert "Traceback" not in capsys.readouterr().err


def test_report_warns_when_volume_passes_what_is_reachable():
    text = edit("growth_per_year     = { value = 0,", "growth_per_year     = { value = 0.2,")
    assert "above the 1,500 orders you call reachable" in render(evaluate(parse(text)))
    assert "Warning: the base scenario" not in render(evaluate(parse(TEXT)))
