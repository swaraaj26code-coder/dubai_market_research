"""Reference calculations R-1 to R-8 from docs/07-calculation-spec.md. Expected values are fixed there."""

from decimal import Decimal as D

import pytest
from conftest import fils

from dvi.economics import MONTH, break_even, ltv, payback, subscription_unit
from dvi.forecast import runway, steady_ebitda, unit_economics
from dvi.inputs import FIXED_MONTHLY, values
from dvi.scoring import WEIGHTS, rank
from dvi.stress import STRESSES
from dvi.tax import (
    TaxYear,
    cheapest_tax_plan,
    corporate_tax,
    load_params,
    relief_eligible_years,
    tax_with_relief_in,
    vat_registration_month,
)

P = load_params()


def test_r1_online_shop(shop):
    u = unit_economics("orders", values(shop.scenarios["base"]), P)
    assert fils(u.net_revenue / D("0.95")) == "200.00"
    assert fils(u.contribution) == "73.55"
    assert fils(u.margin * 100) == "38.71"
    assert fils(u.after_acquisition) == "6.88"
    assert fils(u.ltv_to_cac) == "1.10"
    assert u.break_even_ignoring_acquisition == 476
    assert u.break_even == 5085


@pytest.mark.parametrize(
    ("test", "expected"),
    [("BASE", "-24675.00"), ("S-1", "-27772.50"), ("S-2", "-74675.00"), ("S-3", "-31675.00"),
     ("S-4", "-53246.43"), ("S-5", "-37770.00"), ("S-6", "-58531.25"), ("S-7", "-29675.00")],
)  # fmt: skip
def test_r1_stress_table(shop, test, expected):
    v = values(shop.scenarios["base"])
    changed = {"BASE": v} | {s.id: s.apply("orders", v) for s in STRESSES}
    assert fils(steady_ebitda("orders", changed[test], P)) == expected


MARKET = {"gmv": D(1_000_000), "refund_rate": D("0.04"), "take_rate": D("0.12"), "payment_fee_rate": D("0.025"),
          "platform_costs": D(10_000), "acquisition": D(40_000)}  # fmt: skip
MARKET |= dict.fromkeys(FIXED_MONTHLY, D(0)) | {"staff": D(90_000)}


def test_r2_marketplace():
    m = MONTH["marketplace"](MARKET, D(1), P["vat_rate"], True, D(0))
    assert m.revenue == 115_200  # neither GMV nor GMV after refunds, nor commission before refunds
    assert m.revenue - m.other_variable == 80_200
    assert m.contribution == 40_200
    assert steady_ebitda("marketplace", MARKET, P) == -49_800
    assert fils(unit_economics("marketplace", MARKET, P).break_even) == "1552106.43"


@pytest.mark.parametrize(("income", "tax"), [(-1, 0), (375_000, 0), (500_000, 11_250), (1_200_000, 74_250)])
def test_r3_corporate_tax(income, tax):
    assert corporate_tax(D(income), P) == tax


YEARS = [TaxYear(2027, D(800_000), D(-300_000)), TaxYear(2028, D(2_000_000), D(250_000)),
         TaxYear(2029, D(2_900_000), D(700_000)), TaxYear(2030, D(3_600_000), D(900_000))]  # fmt: skip


@pytest.mark.parametrize(
    ("relief", "total"),
    [((2027, 2028, 2029), 47_250), ((2028, 2029), 20_250), ((2029,), 37_125), ((), 66_375)],
)
def test_r4_relief_choices(relief, total):
    assert tax_with_relief_in(YEARS, relief, P).total == total


def test_r4_engine_finds_the_cheapest():
    plan = cheapest_tax_plan(YEARS, P)
    assert (plan.relief_years, plan.total) == ((2028, 2029), 20_250)


def test_relief_ends_after_2029_and_after_passing_the_limit():
    with pytest.raises(ValueError):
        tax_with_relief_in(YEARS, (2030,), P)
    big_then_small = [TaxYear(2027, D(3_000_001), D(1)), TaxYear(2028, D(100), D(1))]
    assert relief_eligible_years(big_then_small, P) == []
    assert relief_eligible_years([TaxYear(2027, D(3_000_000), D(1))], P) == [2027]


def test_r5_vat_registration():
    sales = [D(20_000) * D("1.1") ** i for i in range(24)]
    assert fils(sum(sales[:11])) == "370623.34"
    assert fils(sum(sales[:12])) == "427685.68"
    assert vat_registration_month(sales, P) == 12
    assert vat_registration_month([D(31_250)] * 60, P) is None  # exactly AED 375,000 is not above it


def test_r6_runway():
    assert fils(runway(D(250_000) - 60_000 - D(60_000) * D("0.15"), D(22_000))) == "8.23"
    assert runway(D(1), D(0)) is None


def test_r7_subscription():
    margin, churn, cac = D(240), D("0.08"), D(900)
    assert fils(ltv(margin, churn, 12)) == "1897.00"
    assert fils(ltv(margin, churn, 36)) == "2850.90"
    u = subscription_unit({"price": D(315), "variable_cost": D(60), "churn": churn, "cac": cac}, D(0), P["vat_rate"])
    assert (u.net_revenue, u.contribution, u.payback_month) == (300, 240, 5)
    assert (fils(u.ltv_to_cac), fils(u.ltv_36 / cac)) == ("2.11", "3.17")


def scores(*numbers):
    return dict(zip(WEIGHTS, map(D, numbers), strict=True))


A = scores(70, 60, 75, 40, 55, 70, 50, 90, 60)
B = scores(60, 65, 65, 85, 60, 65, 45, 50, 70)
C = scores(45, 50, 40, 70, 50, 80, 40, 40, 65)


def test_r8_ranking():
    ranked, review = rank({"A": A, "B": B, "C": C})
    assert [(r.name, fils(r.score), r.rank) for r in ranked] == [
        ("A", "64.50", 1),
        ("B", "64.00", 2),
        ("C", "51.75", 3),
    ]
    swaps = {
        "verified_demand halved",
        "unit_economics halved",
        "scalability halved",
        "capital_efficiency raised by half",
    }
    assert [set(r.unstable_when) for r in ranked] == [swaps, swaps, set()]
    assert review == []


def test_tie_is_shown_as_a_tie():
    ranked, _ = rank({"A": A | {"scalability": D(80)}, "B": B, "C": C})
    assert [(r.rank, r.tied) for r in ranked] == [(1, True), (1, True), (3, False)]


def test_missing_criterion_goes_to_review():
    ranked, review = rank({"A": A | {"execution": None}, "B": B})
    assert ([r.name for r in ranked], review) == (["B"], ["A"])


def test_weights_match_the_brief():
    assert list(WEIGHTS.values()) == [20, 15, 20, 10, 10, 10, 5, 5, 5]
    assert sum(WEIGHTS.values()) == 100


def test_never_breaks_even_or_pays_back():
    assert break_even(D(100), D(0)) is None
    assert break_even(D(100), D(-1)) is None
    assert payback(D(100), [D(1)] * 12) is None
