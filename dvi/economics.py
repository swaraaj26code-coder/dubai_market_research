"""Per-customer and per-month economics for the three business models (formulas F-01 to F-16)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_CEILING, Decimal

ZERO, ONE = Decimal(0), Decimal(1)
V = dict[str, Decimal]


@dataclass(frozen=True)
class Month:
    """One month of trading, before fixed costs. Costs exclude VAT."""

    volume: Decimal  # orders, active customers, or GMV
    revenue: Decimal  # excludes VAT when registered
    output_vat: Decimal
    product_cost: Decimal
    other_variable: Decimal
    acquisition: Decimal
    customers_end: Decimal = ZERO  # subscription only

    @property
    def contribution(self) -> Decimal:
        return self.revenue - self.product_cost - self.other_variable - self.acquisition


@dataclass(frozen=True)
class UnitEconomics:
    net_revenue: Decimal  # per order, per customer-month, or per AED of GMV
    contribution: Decimal  # before acquisition
    after_acquisition: Decimal
    break_even: Decimal | None  # monthly volume, None means never
    break_even_ignoring_acquisition: Decimal | None
    ltv_12: Decimal | None = None
    ltv_36: Decimal | None = None
    ltv_to_cac: Decimal | None = None  # uses the 12-month LTV
    payback_month: int | None = None

    @property
    def margin(self) -> Decimal:
        return self.contribution / self.net_revenue if self.net_revenue else ZERO


def net_price(price_incl_vat: Decimal, vat_rate: Decimal, registered: bool = True) -> Decimal:
    return price_incl_vat / (ONE + vat_rate) if registered else price_incl_vat


def ltv(monthly_margin: Decimal, churn: Decimal, months: int) -> Decimal:
    """Always limited to a number of months. There is no open-ended version."""
    return sum((monthly_margin * (ONE - churn) ** t for t in range(months)), ZERO)


def payback(cac: Decimal, margins: list[Decimal]) -> int | None:
    """First month in which cumulative margin reaches the acquisition cost."""
    total = ZERO
    for month, margin in enumerate(margins, start=1):
        total += margin
        if total >= cac:
            return month
    return None


def _ratio(value: Decimal, cac: Decimal) -> Decimal | None:
    return value / cac if cac else None


def break_even(fixed: Decimal, per_unit: Decimal, whole: bool = True) -> Decimal | None:
    if per_unit <= 0:
        return None
    result = fixed / per_unit
    return result.to_integral_value(ROUND_CEILING) if whole else result


# --- Orders: shops, services, retail -------------------------------------------------------------


def order_costs(v: V, vat: Decimal, registered: bool = True) -> tuple[Decimal, Decimal, Decimal]:
    """Net revenue, product cost and other variable cost of one average order."""
    revenue = net_price(v["price"], vat, registered) * (ONE - v["return_rate"])
    product = v["unit_cost"] * (ONE - v["return_rate"] * v["recovered_share"])
    other = (
        v["delivery_cost"] * (ONE + v["return_rate"])
        + v["price"] * v["payment_fee_rate"]
        + v["payment_fee_fixed"]
        + v["packaging"]
    )
    return revenue, product, other


def orders_unit(v: V, fixed: Decimal, vat: Decimal) -> UnitEconomics:
    revenue, product, other = order_costs(v, vat)
    contribution = revenue - product - other
    after = contribution - v["cac"] / v["orders_per_customer"]
    # First order in month 1, the rest spread evenly over the following 11 months.
    repeat = contribution * (v["orders_per_customer"] - ONE) / 11
    value = contribution * v["orders_per_customer"]
    return UnitEconomics(
        revenue, contribution, after, break_even(fixed, after), break_even(fixed, contribution),
        ltv_12=value, ltv_to_cac=_ratio(value, v["cac"]),
        payback_month=payback(v["cac"], [contribution] + [repeat] * 11),
    )  # fmt: skip


def orders_month(v: V, scale: Decimal, vat: Decimal, registered: bool, _prev: Decimal) -> Month:
    n = v["volume"] * scale
    revenue, product, other = order_costs(v, vat, registered)
    output_vat = revenue * vat if registered else ZERO
    return Month(n, n * revenue, n * output_vat, n * product, n * other, n / v["orders_per_customer"] * v["cac"])


# --- Subscription: SaaS and memberships ----------------------------------------------------------


def subscription_unit(v: V, fixed: Decimal, vat: Decimal) -> UnitEconomics:
    revenue = net_price(v["price"], vat)
    margin = revenue - v["variable_cost"]
    after = margin - v["churn"] * v["cac"]  # each lost customer must be replaced
    value = ltv(margin, v["churn"], 12)
    return UnitEconomics(
        revenue, margin, after, break_even(fixed, after), break_even(fixed, margin),
        ltv_12=value, ltv_36=ltv(margin, v["churn"], 36), ltv_to_cac=_ratio(value, v["cac"]),
        payback_month=payback(v["cac"], [margin * (ONE - v["churn"]) ** t for t in range(60)]),
    )  # fmt: skip


def subscription_month(v: V, scale: Decimal, vat: Decimal, registered: bool, prev: Decimal) -> Month:
    """Volume is new customers per month. Customers who leave do so before the month is billed."""
    new = v["volume"] * scale
    active = prev * (ONE - v["churn"]) + new
    price = net_price(v["price"], vat, registered)
    return Month(
        active, active * price, active * price * vat if registered else ZERO,
        ZERO, active * v["variable_cost"], new * v["cac"], customers_end=active,
    )  # fmt: skip


# --- Marketplace ---------------------------------------------------------------------------------


def marketplace_unit(v: V, fixed: Decimal, _vat: Decimal) -> UnitEconomics:
    """Per AED of GMV. Revenue is commission after refunds, never GMV."""
    revenue = (ONE - v["refund_rate"]) * v["take_rate"]
    contribution = revenue - v["payment_fee_rate"]
    after = contribution - (v["platform_costs"] + v["acquisition"]) / v["gmv"]
    return UnitEconomics(
        revenue, contribution, after,
        break_even(fixed + v["platform_costs"] + v["acquisition"], contribution, whole=False),
        break_even(fixed + v["platform_costs"], contribution, whole=False),
    )  # fmt: skip


def marketplace_month(v: V, scale: Decimal, vat: Decimal, registered: bool, _prev: Decimal) -> Month:
    """The take rate excludes VAT. Before registration no VAT is added to it."""
    gmv = v["gmv"] * scale
    revenue = gmv * (ONE - v["refund_rate"]) * v["take_rate"]
    return Month(
        gmv, revenue, revenue * vat if registered else ZERO,
        ZERO, gmv * v["payment_fee_rate"] + v["platform_costs"], v["acquisition"],
    )  # fmt: skip


UNIT = {"orders": orders_unit, "subscription": subscription_unit, "marketplace": marketplace_unit}
MONTH = {"orders": orders_month, "subscription": subscription_month, "marketplace": marketplace_month}
