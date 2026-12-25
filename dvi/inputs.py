"""Input definitions and checks. A missing or mislabelled input stops the calculation."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

AED, SHARE, COUNT, MONTHS = "AED", "share", "count", "months"
AED_VAT = "AED incl. VAT"  # keeps VAT-inclusive prices from being used as revenue
BASES = ("evidence", "founder_input", "illustrative")
SCENARIOS = ("conservative", "base", "optimistic")


class InputError(ValueError):
    """The idea file is incomplete or inconsistent."""


@dataclass(frozen=True)
class Input:
    value: Decimal
    unit: str
    basis: str
    claim: str | None = None
    note: str | None = None


# Inputs that every business needs.
FIXED_MONTHLY = (
    "office_warehouse", "staff", "founder_pay", "health_insurance", "gratuity", "technology",
    "fixed_marketing", "insurance", "accounting_audit", "e_invoicing", "licence_renewal",
)  # fmt: skip
SETUP = ("licence_setup", "visas_setup", "other_setup", "equipment")
COMMON = dict.fromkeys(FIXED_MONTHLY + SETUP, AED) | {
    "contingency_rate": SHARE,
    "ramp_months": MONTHS,
    "growth_per_year": SHARE,
    "fixed_cost_growth_per_year": SHARE,
    "receivable_months": MONTHS,
    "equipment_life_months": MONTHS,
    "vat_share_of_costs": SHARE,
    "reachable_volume": COUNT,
    "weeks_to_licence": COUNT,
    "fixed_cost_per_doubling": SHARE,
}
MODEL_INPUTS = {
    "orders": {
        "price": AED_VAT, "unit_cost": AED, "delivery_cost": AED, "return_rate": SHARE,
        "recovered_share": SHARE, "payment_fee_rate": SHARE, "payment_fee_fixed": AED, "packaging": AED,
        "cac": AED, "orders_per_customer": COUNT, "volume": COUNT, "inventory_months": MONTHS,
    },
    "subscription": {
        "price": AED_VAT, "variable_cost": AED, "churn": SHARE, "cac": AED, "volume": COUNT,
    },
    "marketplace": {
        "gmv": AED, "refund_rate": SHARE, "take_rate": SHARE, "payment_fee_rate": SHARE,
        "platform_costs": AED, "acquisition": AED,
    },
}  # fmt: skip
# Inputs that must be stated separately in each scenario.
DRIVERS = {
    "orders": ("volume", "price", "cac", "orders_per_customer", "unit_cost", "ramp_months"),
    "subscription": ("volume", "price", "cac", "churn", "variable_cost", "ramp_months"),
    "marketplace": ("gmv", "take_rate", "acquisition", "platform_costs", "refund_rate", "ramp_months"),
}
MUST_BE_POSITIVE = ("price", "orders_per_customer", "volume", "gmv", "take_rate", "equipment_life_months",
                    "ramp_months", "cac", "reachable_volume")  # fmt: skip
WHOLE = ("ramp_months", "receivable_months", "equipment_life_months")
OPTIONAL = {"acquisition_payback_months": MONTHS}  # for marketplaces, where it cannot be derived
MAY_BE_NEGATIVE = ("growth_per_year", "fixed_cost_growth_per_year")

Inputs = dict[str, Input]


def values(inputs: Inputs) -> dict[str, Decimal]:
    return {name: i.value for name, i in inputs.items()}


def check(model: str, scenario: str, inputs: Inputs) -> None:
    """Raise one error that lists every problem, so a file can be fixed in one pass."""
    if model not in MODEL_INPUTS:
        raise InputError(f"unknown model '{model}', use one of {', '.join(MODEL_INPUTS)}")
    wanted = COMMON | MODEL_INPUTS[model]
    allowed = wanted | OPTIONAL
    bad = [f"missing: {n} ({u})" for n, u in wanted.items() if n not in inputs]
    for n, i in inputs.items():
        if n not in allowed:
            bad.append(f"unknown input: {n}")
            continue
        if i.unit != allowed[n]:
            bad.append(f"{n}: unit is '{i.unit}', must be '{allowed[n]}'")
        if not i.value.is_finite():
            bad.append(f"{n}: not a number")
            continue
        if i.basis not in BASES:
            bad.append(f"{n}: basis is '{i.basis}', must be one of {', '.join(BASES)}")
        if i.basis == "evidence" and not i.claim:
            bad.append(f"{n}: basis 'evidence' needs a claim ID")
        if i.value < 0 and n not in MAY_BE_NEGATIVE:
            bad.append(f"{n}: cannot be negative")
        if i.value <= -1 and n in MAY_BE_NEGATIVE:
            bad.append(f"{n}: must be above -1")
        if allowed[n] == SHARE and i.value > 1 and n not in (*MAY_BE_NEGATIVE, "fixed_cost_per_doubling"):
            bad.append(f"{n}: a share must be between 0 and 1, for example 0.05 for 5%")
        if n in MUST_BE_POSITIVE and i.value <= 0:
            bad.append(f"{n}: must be above zero")
        if n == "orders_per_customer" and 0 < i.value < 1:
            bad.append(f"{n}: cannot be below 1")
        if n in WHOLE and i.value != i.value.to_integral_value():
            bad.append(f"{n}: must be a whole number of months")
        if i.value == 0 and (n in FIXED_MONTHLY or n in SETUP) and not i.note:
            bad.append(f"{n}: a zero cost needs a note that says why")
    if bad:
        raise InputError(f"{scenario} scenario:\n  " + "\n  ".join(bad))
