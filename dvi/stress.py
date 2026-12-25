"""Seven stress tests. Each changes the base inputs on its own."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal as D

from .economics import V

VOLUME = {"orders": "volume", "subscription": "volume", "marketplace": "gmv"}
CAC = {"orders": "cac", "subscription": "cac", "marketplace": "acquisition"}
PRICE = {"orders": "price", "subscription": "price", "marketplace": "take_rate"}
SUPPLIER = {"orders": "unit_cost", "subscription": "variable_cost", "marketplace": "platform_costs"}


def _times(v: V, **factors: str) -> V:
    return v | {name: v[name] * D(f) for name, f in factors.items()}


def _fixed_up(_model: str, v: V) -> V:
    from .inputs import FIXED_MONTHLY

    return _times(v, **dict.fromkeys(FIXED_MONTHLY, "1.2"))


def _retention(model: str, v: V) -> V:
    if model == "orders":  # half of the repeat orders are lost
        return v | {"orders_per_customer": 1 + (v["orders_per_customer"] - 1) / 2}
    if model == "subscription":
        return v | {"churn": min(D(1), v["churn"] * D("1.5"))}
    return _times(v, acquisition="1.25")  # more must be spent to hold the same GMV


@dataclass(frozen=True)
class Stress:
    id: str
    label: str
    apply: Callable[[str, V], V]


STRESSES = (
    Stress("S-1", "Volume -30%", lambda m, v: _times(v, **{VOLUME[m]: "0.7"})),
    Stress("S-2", "Acquisition cost +50%", lambda m, v: _times(v, **{CAC[m]: "1.5"})),
    Stress("S-3", "Fixed operating costs +20%", _fixed_up),
    Stress("S-4", "Weaker customer retention", _retention),
    Stress("S-5", "Supplier cost +10%", lambda m, v: _times(v, **{SUPPLIER[m]: "1.1"})),
    Stress("S-6", "New competitor: price -5%, acquisition cost +20%",
           lambda m, v: _times(v, **{PRICE[m]: "0.95", CAC[m]: "1.2"})),
    Stress("S-7", "Compliance +AED 5,000 a month",
           lambda _m, v: v | {"licence_renewal": v["licence_renewal"] + 5000}),
)  # fmt: skip
