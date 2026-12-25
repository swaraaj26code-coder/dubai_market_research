"""UAE tax rules, read from the dated parameter table. Tax periods are calendar years."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from decimal import Decimal
from functools import cache
from importlib.resources import files
from itertools import combinations

ZERO = Decimal(0)


@dataclass(frozen=True)
class Params:
    version: str
    values: dict[str, Decimal]
    details: dict[str, dict]

    def __getitem__(self, name: str) -> Decimal:
        return self.values[name]

    def unconfirmed(self) -> list[dict]:
        """Parameters whose official text has not been read in full."""
        return [d | {"name": n} for n, d in self.details.items() if d["status"] != "PRIMARY_READ"]


@cache
def load_params() -> Params:
    raw = tomllib.loads(files("dvi").joinpath("uae_params.toml").read_text("utf-8"), parse_float=Decimal)
    version = raw.pop("version")
    return Params(version, {n: Decimal(d["value"]) for n, d in raw.items()}, raw)


def corporate_tax(taxable_income: Decimal, p: Params) -> Decimal:
    return max(ZERO, taxable_income - p["ct_zero_band"]) * p["ct_rate"]


@dataclass(frozen=True)
class TaxYear:
    year: int
    revenue: Decimal
    profit: Decimal  # taxable income before losses brought forward, negative for a loss


@dataclass(frozen=True)
class TaxPlan:
    relief_years: tuple[int, ...]  # years in which Small Business Relief is claimed
    tax_by_year: dict[int, Decimal]

    @property
    def total(self) -> Decimal:
        return sum(self.tax_by_year.values(), ZERO)


def relief_eligible_years(years: list[TaxYear], p: Params) -> list[int]:
    """Relief ends for good once revenue passes the limit in any year."""
    out = []
    for y in years:
        if y.revenue > p["sbr_revenue_limit"]:
            break
        if y.year <= p["sbr_last_period_end_year"]:
            out.append(y.year)
    return out


def tax_with_relief_in(years: list[TaxYear], relief: tuple[int, ...], p: Params) -> TaxPlan:
    """A relief year pays nothing and can neither create nor use a loss. Earlier losses are kept."""
    if not set(relief) <= set(relief_eligible_years(years, p)):
        raise ValueError(f"Small Business Relief is not available in all of {relief}")
    losses, tax = ZERO, {}
    for y in years:
        if y.year in relief:
            tax[y.year] = ZERO
        elif y.profit <= 0:
            losses -= y.profit
            tax[y.year] = ZERO
        else:
            used = min(losses, y.profit * p["loss_offset_cap"])
            losses -= used
            tax[y.year] = corporate_tax(y.profit - used, p)
    return TaxPlan(tuple(relief), tax)


def cheapest_tax_plan(years: list[TaxYear], p: Params) -> TaxPlan:
    """Try every combination of relief years. Ties go to the plan with fewer claims, which keeps losses."""
    ok = relief_eligible_years(years, p)
    plans = [tax_with_relief_in(years, c, p) for n in range(len(ok) + 1) for c in combinations(ok, n)]
    return min(plans, key=lambda plan: plan.total)


def vat_registration_month(supplies: list[Decimal], p: Params) -> int | None:
    """First month (1 = first) in which VAT registration is triggered, or None."""
    window = int(p["vat_lookback_months"])
    for i, current in enumerate(supplies):
        if sum(supplies[max(0, i + 1 - window) : i + 1], ZERO) > p["vat_mandatory_threshold"]:
            return i + 1
        if current > p["vat_mandatory_threshold"]:  # forward 30-day test
            return i + 1
    return None
