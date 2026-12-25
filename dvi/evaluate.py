"""Run every calculation for one idea."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from .forecast import Forecast, forecast, steady_ebitda
from .gates import Evidence, GateResult, risk_class, run_gates, verdict
from .idea import Idea
from .inputs import values
from .scoring import RATED, demand_points, points, total
from .stress import STRESSES
from .tax import Params, load_params


@dataclass(frozen=True)
class CapitalCase:
    capital: Decimal
    supplied: bool
    gates: list[GateResult]
    verdict: str
    risk: tuple[str, str]
    scores: dict[str, Decimal | None]
    score: Decimal | None


@dataclass(frozen=True)
class Evaluation:
    idea: Idea
    params: Params
    forecasts: dict[str, Forecast]  # by scenario
    stressed: dict[str, Forecast]  # by stress ID, applied to base
    stress_ebitda: dict[str, Decimal]  # ramped-up month, "BASE" included
    evidence: Evidence
    cases: list[CapitalCase]


def evaluate(idea: Idea, evidence: Evidence | None = None, params: Params | None = None) -> Evaluation:
    p, evidence = params or load_params(), evidence or Evidence()
    v = {s: values(i) for s, i in idea.scenarios.items()}
    forecasts = {s: forecast(idea.model, v[s], idea.start, p) for s in v}
    changed = {s.id: s.apply(idea.model, v["base"]) for s in STRESSES}
    stressed = {s: forecast(idea.model, x, idea.start, p) for s, x in changed.items()}
    ebitda = {s: steady_ebitda(idea.model, x, p) for s, x in ({"BASE": v["base"]} | changed).items()}

    base, unit, reachable = forecasts["base"], forecasts["base"].unit, v["base"]["reachable_volume"]
    payback = v["base"].get("acquisition_payback_months")
    if payback is None and unit.payback_month is not None:
        payback = Decimal(unit.payback_month)
    if payback is None and unit.ltv_12 is not None:
        payback = Decimal("Infinity")  # calculated, and never recovered

    cases = []
    for capital, supplied in idea.profile.capital_cases():
        gates = run_gates(idea.licensable, evidence, reachable, base, forecasts["conservative"], stressed, capital)
        need = forecasts["conservative"].peak_funding_need()
        scores = {
            "verified_demand": demand_points(
                reachable / unit.break_even if unit.break_even else Decimal(0), evidence.verified_signals
            ),
            "unit_economics": points("unit_economics", unit.margin),
            "capital_efficiency": points("capital_efficiency", need / capital) if capital else Decimal(0),
            "acquisition": None
            if payback is None
            else Decimal(0)
            if payback.is_infinite()
            else points("acquisition", payback),
            "regulation_operations": points("regulation_operations", v["base"]["weeks_to_licence"]),
            "scalability": points("scalability", v["base"]["fixed_cost_per_doubling"]),
        } | {r: idea.ratings.get(r) for r in RATED}
        risk = risk_class({"BASE": base} | stressed, capital, idea.risks)
        cases.append(CapitalCase(capital, supplied, gates, verdict(gates), risk, scores, total(scores)))
    return Evaluation(idea, p, forecasts, stressed, ebitda, evidence, cases)
