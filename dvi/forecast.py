"""Month-by-month forecast with VAT, corporate tax and cash timing (F-16 to F-21)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from .economics import MONTH, UNIT, UnitEconomics, V
from .inputs import FIXED_MONTHLY
from .tax import Params, TaxPlan, TaxYear, cheapest_tax_plan, vat_registration_month

ZERO, ONE = Decimal(0), Decimal(1)
HORIZON = 60


@dataclass(frozen=True)
class MonthRow:
    index: int  # 1 = first month of trading
    year: int
    volume: Decimal
    revenue: Decimal
    contribution: Decimal
    ebitda: Decimal
    depreciation: Decimal
    cash_flow: Decimal
    cumulative_cash: Decimal  # before any funding
    gross: Decimal  # revenue less goods, or less the cost of serving customers when no goods are sold


@dataclass(frozen=True)
class YearRow:
    year: int
    months: int
    revenue: Decimal
    ebitda: Decimal  # year 1 includes set-up costs other than equipment
    depreciation: Decimal
    tax: Decimal
    net_income: Decimal
    cumulative_cash: Decimal


@dataclass(frozen=True)
class Forecast:
    unit: UnitEconomics
    setup_cost: Decimal  # paid before month 1, including contingency
    rows: list[MonthRow]
    vat_month: int | None  # month in which registration is triggered
    tax: TaxPlan
    equipment_cost: Decimal  # the part of set-up that is capital expenditure

    def peak_funding_need(self, months: int = HORIZON) -> Decimal:
        return max(self.setup_cost, -min(r.cumulative_cash for r in self.rows[:months]))

    def cash_out_month(self, funding: Decimal, months: int = HORIZON) -> int | None:
        """First month that ends below zero. 0 means set-up alone cannot be paid."""
        if funding < self.setup_cost:
            return 0
        return next((r.index for r in self.rows[:months] if funding + r.cumulative_cash < 0), None)

    def roi(self, months: int = HORIZON) -> Decimal | None:
        """Net cash generated divided by the most cash ever tied up. No resale value."""
        invested = self.peak_funding_need(months)
        return self.rows[months - 1].cumulative_cash / invested if invested > 0 else None

    def by_year(self) -> list[YearRow]:
        """Totals per tax year. The first and last may be part years."""
        out = []
        for year, tax in self.tax.tax_by_year.items():
            rows = [r for r in self.rows if r.year == year]
            revenue, ebitda, depreciation = (
                sum((getattr(r, f) for r in rows), ZERO) for f in ("revenue", "ebitda", "depreciation")
            )
            out.append(YearRow(year, len(rows), revenue, ebitda, depreciation, tax,
                               ebitda - depreciation - tax, rows[-1].cumulative_cash))  # fmt: skip
        return out


def runway(cash: Decimal, monthly_outflow: Decimal) -> Decimal | None:
    """Months of cash left. None when cash is not falling."""
    return cash / monthly_outflow if monthly_outflow > 0 else None


def fixed_costs(v: V) -> Decimal:
    return sum((v[name] for name in FIXED_MONTHLY), ZERO)


def unit_economics(model: str, v: V, p: Params) -> UnitEconomics:
    return UNIT[model](v, fixed_costs(v), p["vat_rate"])


def steady_volume(model: str, v: V) -> Decimal:
    """Volume once ramped up. For subscriptions this is active customers, not new ones."""
    if model == "marketplace":
        return v["gmv"]
    if model == "subscription":
        return v["volume"] / v["churn"] if v["churn"] > 0 else v["volume"] * HORIZON
    return v["volume"]


def steady_ebitda(model: str, v: V, p: Params) -> Decimal:
    """One ramped-up, VAT-registered month."""
    prev = steady_volume(model, v) if model == "subscription" else ZERO
    return MONTH[model](v, ONE, p["vat_rate"], True, prev).contribution - fixed_costs(v)


def _scale(v: V, m: int) -> Decimal:
    return min(ONE, Decimal(m) / v["ramp_months"]) * (ONE + v["growth_per_year"]) ** ((m - 1) // 12)


def forecast(model: str, v: V, start: tuple[int, int], p: Params) -> Forecast:
    """Forecast 60 months from start (year, month).

    VAT on costs is lost before registration and reclaimed after it. Corporate tax and VAT due after the
    horizon are charged in the last month, so cash is never overstated.
    """
    vat, months = p["vat_rate"], range(1, HORIZON + 1)
    scales = [_scale(v, m) for m in months]
    monthly = fixed_costs(v)
    fixed = [monthly * (ONE + v["fixed_cost_growth_per_year"]) ** ((m - 1) // 12) for m in months]

    def trade(registered_from: int) -> list:
        out, active = [], ZERO
        for m in months:
            row = MONTH[model](v, scales[m - 1], vat, m >= registered_from, active)
            active = row.customers_end
            out.append(row)
        return out

    trigger = vat_registration_month([t.revenue for t in trade(HORIZON + 1)], p)
    registered_from = trigger + 1 if trigger else HORIZON + 1
    traded = trade(registered_from)

    other_setup = v["licence_setup"] + v["visas_setup"] + v["other_setup"]
    lost_vat = vat * v["vat_share_of_costs"]  # set-up happens before registration
    equipment = v["equipment"] * (ONE + lost_vat)
    setup_expense = other_setup * (ONE + lost_vat) + (other_setup + v["equipment"]) * v["contingency_rate"]
    life, delay = int(v["equipment_life_months"]), int(v["receivable_months"])

    ebitda, depreciation, flows, vat_due, stock = [], [], [], [], ZERO
    for m, t in zip(months, traded, strict=True):
        costs = t.revenue - t.contribution + fixed[m - 1]
        input_vat = costs * lost_vat
        registered = m >= registered_from
        profit = t.contribution - fixed[m - 1] - (ZERO if registered else input_vat)
        ebitda.append(profit - (setup_expense if m == 1 else ZERO))
        depreciation.append(equipment / life if m <= life else ZERO)
        vat_due.append(t.output_vat - input_vat if registered else ZERO)
        new_stock = v.get("inventory_months", ZERO) * t.product_cost
        paid_in = traded[m - 1 - delay] if m > delay else None
        received = paid_in.revenue + paid_in.output_vat if paid_in else ZERO
        flows.append(received - costs - input_vat - (new_stock - stock))
        stock = new_stock

    # VAT is settled in the month after each period of three registered months.
    period = int(p["vat_period_months"])
    for i in range(registered_from - 1, HORIZON, period):
        flows[min(i + period, HORIZON - 1)] -= sum(vat_due[i : i + period], ZERO)

    calendar = [(start[0] + (start[1] - 1 + i) // 12, (start[1] - 1 + i) % 12 + 1) for i in range(HORIZON)]
    years = []
    for year in sorted({y for y, _ in calendar}):
        idx = [i for i, (y, _) in enumerate(calendar) if y == year]
        profit = sum((ebitda[i] - depreciation[i] for i in idx), ZERO)
        years.append(TaxYear(year, sum((traded[i].revenue for i in idx), ZERO), profit))
    plan = cheapest_tax_plan(years, p)
    for year, amount in plan.tax_by_year.items():
        last = max(i for i, (y, _) in enumerate(calendar) if y == year)
        flows[min(last + int(p["ct_payment_delay_months"]), HORIZON - 1)] -= amount

    setup_cash = setup_expense + equipment
    rows, cash = [], -setup_cash
    for i, t in enumerate(traded):
        cash += flows[i]
        rows.append(MonthRow(i + 1, calendar[i][0], t.volume, t.revenue, t.contribution,
                             ebitda[i], depreciation[i], flows[i], cash,
                             t.revenue - (t.product_cost or t.other_variable)))  # fmt: skip
    return Forecast(unit_economics(model, v, p), setup_cash, rows, trigger, plan, equipment)
