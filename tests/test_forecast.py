"""Forecasts checked against figures worked out by hand."""

from decimal import Decimal as D

import pytest

from dvi.forecast import forecast
from dvi.inputs import COMMON, FIXED_MONTHLY, MODEL_INPUTS, SETUP
from dvi.tax import load_params

P = load_params()


def business(**changes):
    """Sells 100 units a month at AED 100, cost 40. Nothing else costs anything unless changed."""
    v = {n: D(0) for n in COMMON | MODEL_INPUTS["orders"]}
    v |= {"price": D(100), "unit_cost": D(40), "volume": D(100), "orders_per_customer": D(1),
          "ramp_months": D(1), "equipment_life_months": D(12)}  # fmt: skip
    return v | {k: D(str(x)) for k, x in changes.items()}


def run(start=(2027, 1), **changes):
    return forecast("orders", business(**changes), start, P)


def test_simple_business_below_every_threshold():
    f = run()
    assert f.vat_month is None  # AED 120,000 a year
    assert f.rows[0].cash_flow == 6_000
    assert f.rows[59].cumulative_cash == 360_000
    assert f.tax.total == 0
    assert f.peak_funding_need() == 0
    assert f.roi() is None


def test_setup_and_contingency_are_paid_before_month_one():
    f = run(licence_setup=20_000, equipment=10_000, contingency_rate="0.1")
    assert f.setup_cost == 33_000
    assert f.peak_funding_need() == 33_000
    assert f.cash_out_month(D(32_999)) == 0
    assert f.cash_out_month(D(33_000)) is None
    assert f.roi() == D(360_000 - 33_000) / 33_000


def test_cash_runs_out_in_the_right_month():
    f = run(staff=8_000)  # loses 2,000 a month
    assert f.cash_out_month(D(10_000)) == 6  # exactly zero after month 5
    assert f.cash_out_month(D(10_000), 5) is None


def test_late_paying_customers_and_stock_tie_up_cash_but_not_profit():
    late, stock = run(receivable_months=2), run(inventory_months=1)
    assert late.rows[0].cash_flow == -4_000
    assert late.peak_funding_need() == 8_000
    assert late.rows[0].ebitda == 6_000
    assert stock.rows[0].cash_flow == 2_000  # 6,000 less 4,000 of stock
    assert stock.rows[1].cash_flow == 6_000


def test_vat_is_collected_then_paid_quarterly():
    f = run(price=1050, volume=100)  # AED 105,000 a month, so registration triggers in month 4
    assert f.vat_month == 4
    assert f.rows[3].revenue == 105_000  # not registered yet, the full price is kept
    assert f.rows[4].revenue == 100_000
    assert f.rows[4].cash_flow == 105_000 - 4_000  # VAT is in the bank until the return
    assert f.rows[7].cash_flow == 105_000 - 4_000 - 15_000  # month 8 pays months 5 to 7


def test_vat_on_costs_is_lost_before_registration():
    f = run(vat_share_of_costs=1)
    assert f.rows[0].cash_flow == 6_000 - 200
    assert f.rows[0].ebitda == 5_800


def test_corporate_tax_follows_the_relief_deadline_and_is_paid_nine_months_later():
    f = run(price=210, volume=1250)  # AED 3 million a year after VAT, profit AED 200,000 a month
    assert f.tax.relief_years == ()  # year 1 includes months at the full price, so it passes AED 3 million
    f = run(price=210, volume=1000)  # AED 2.4 million a year after VAT, profit AED 160,000 a month
    assert f.tax.relief_years == (2027, 2028, 2029)
    assert f.tax.tax_by_year[2030] == (D(1_920_000) - 375_000) * D("0.09")
    usual = f.rows[56].cash_flow
    assert usual - f.rows[44 + 12].cash_flow == 0
    paid = f.rows[47 + 9].cash_flow  # September 2031
    assert paid == f.rows[53].cash_flow - f.tax.tax_by_year[2030]


def test_part_years_when_starting_mid_year():
    f = run(start=(2027, 7))
    assert [(y.year, y.months) for y in f.by_year()] == [
        (2027, 6),
        (2028, 12),
        (2029, 12),
        (2030, 12),
        (2031, 12),
        (2032, 6),
    ]


def test_ramp_and_growth():
    f = run(ramp_months=4, growth_per_year="0.1")
    assert [r.volume for r in f.rows[:5]] == [25, 50, 75, 100, 100]
    assert f.rows[12].volume == 110


@pytest.mark.parametrize(
    "changes",
    [{}, {"staff": 9_000}, {"price": 1050, "receivable_months": 1, "inventory_months": 2, "vat_share_of_costs": "0.5"}],
)
def test_cash_reconciles_with_profit(changes):
    """Over 60 months, cash equals profit after tax, less receivables and stock still outstanding, plus depreciation."""
    f = run(licence_setup=5_000, equipment=12_000, **changes)
    v = business(**changes)
    last = f.rows[59]
    registered = f.vat_month is not None
    owed = v["receivable_months"] * last.revenue * (1 + (P["vat_rate"] if registered else 0))
    stock = v["inventory_months"] * v["unit_cost"] * v["volume"]
    profit = sum(r.ebitda for r in f.rows) - f.tax.total
    equipment = D(12_000) * (1 + P["vat_rate"] * v["vat_share_of_costs"])
    assert abs(last.cumulative_cash - (profit - equipment - owed - stock)) < D("0.0001")


def test_subscription_customer_count():
    v = {n: D(0) for n in COMMON | MODEL_INPUTS["subscription"]}
    v |= {
        "price": D(100),
        "volume": D(10),
        "churn": D("0.1"),
        "cac": D(1),
        "ramp_months": D(1),
        "equipment_life_months": D(1),
    }
    assert [r.volume for r in forecast("subscription", v, (2027, 1), P).rows[:3]] == [10, 19, D("27.1")]


def test_cost_lists_are_complete():
    assert set(FIXED_MONTHLY + SETUP) <= set(COMMON)
