"""Seven rejection gates and the risk class. A gate passes only on evidence, never by default."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal

from .forecast import Forecast

PASS, FAIL, REVIEW = "PASS", "FAIL", "NEEDS_REVIEW"
GATES = {
    "RG-1": "Legal: the activity can be licensed for this founder",
    "RG-2": "Evidence: every critical claim is verified",
    "RG-3": "Demand: verified evidence that people pay",
    "RG-4": "Volume: break-even is within reachable volume",
    "RG-5": "Unit economics: contribution after acquisition is positive",
    "RG-6": "Capital: conservative funding need is within available capital",
    "RG-7": "Resilience: no stress test runs out of cash within 6 months",
}
PAID_SIGNALS = ("MARKET_TRANSACTION", "OWN_TRANSACTION")


@dataclass(frozen=True)
class Evidence:
    """Summary of the evidence store for one opportunity."""

    critical_statuses: tuple[str, ...] = ()  # verification status of each critical claim
    verified_signals: tuple[str, ...] = ()  # demand signals with status VERIFIED
    demand_refuted: bool = False  # verified evidence that people do not pay
    material_statuses: tuple[str, ...] = ()  # the same for each material claim


@dataclass(frozen=True)
class GateResult:
    gate_id: str
    outcome: str
    reason: str


def verdict(results: list[GateResult]) -> str:
    """REJECTED if any gate fails, NEEDS_REVIEW if any is open or absent, otherwise PASSED."""
    outcomes = {r.gate_id: r.outcome for r in results}
    if FAIL in outcomes.values():
        return "REJECTED"
    if set(outcomes) != set(GATES) or REVIEW in outcomes.values():
        return "NEEDS_REVIEW"
    return "PASSED"


def run_gates(
    licensable: bool | None,
    evidence: Evidence,
    reachable: Decimal,
    base: Forecast,
    conservative: Forecast,
    stressed: Mapping[str, Forecast],
    capital: Decimal,
) -> list[GateResult]:
    out = []

    def add(gate: str, outcome: str, reason: str) -> None:
        out.append(GateResult(gate, outcome, reason))

    if licensable is None:
        add("RG-1", REVIEW, "not yet confirmed from an official source")
    else:
        add("RG-1", PASS if licensable else FAIL,
            "confirmed as licensable" if licensable else "cannot be licensed for this founder")  # fmt: skip

    statuses = evidence.critical_statuses
    open_claims = [s for s in statuses if s != "VERIFIED"]
    if "CONTRADICTED" in statuses:
        add("RG-2", FAIL, "a critical claim is contradicted")
    elif not statuses or open_claims:
        why = (
            f"{len(open_claims)} of {len(statuses)} critical claims not verified"
            if statuses
            else "no critical claims recorded"
        )
        add("RG-2", REVIEW, why)
    else:
        add("RG-2", PASS, f"all {len(statuses)} critical claims verified")

    if evidence.demand_refuted:
        add("RG-3", FAIL, "verified evidence shows people do not pay")
    elif any(s in PAID_SIGNALS for s in evidence.verified_signals):
        add("RG-3", PASS, "verified payments exist")
    else:
        add("RG-3", REVIEW, "no verified evidence of payment")

    unit = base.unit
    if unit.break_even is None:
        add("RG-4", FAIL, "never breaks even at any volume")
    else:
        ok = unit.break_even <= reachable
        add("RG-4", PASS if ok else FAIL, f"break-even {unit.break_even:,.0f} a month, reachable {reachable:,.0f}")

    ok = unit.after_acquisition > 0
    add("RG-5", PASS if ok else FAIL, f"AED {unit.after_acquisition:,.2f} per unit after acquisition")

    need = conservative.peak_funding_need()
    add(
        "RG-6",
        PASS if need <= capital else FAIL,
        f"needs AED {need:,.0f} in the cautious case, available AED {capital:,.0f}",
    )

    early = {s: m for s, f in stressed.items() if (m := f.cash_out_month(capital, 6)) is not None}
    if early:
        if 0 in early.values():
            why = "available capital does not cover set-up"
        else:
            why = (f"money runs out within 6 months in {len(early)} of {len(stressed)} stress tests, "
                   f"soonest in month {min(early.values())}")  # fmt: skip
        add("RG-7", FAIL, why)
    else:
        add("RG-7", PASS, "cash lasts at least 6 months in every stress test")
    return out


RISK_CATEGORIES = (
    "market", "regulatory", "financial", "operational", "competition", "supplier", "customer_acquisition",
    "cash_flow", "scalability", "technology", "execution", "economic_geopolitical",
)  # fmt: skip


@dataclass(frozen=True)
class Risk:
    category: str
    description: str
    likelihood_basis: str  # a claim ID, or "judgement"
    mitigation: str
    owner: str
    residual: str
    warning_sign: str
    critical: bool = False
    stress: str | None = None  # stress test that measures the effect in AED
    likelihood: str = "NOT_RATED"  # LOW, MEDIUM or HIGH: a judgement, never a probability


def risk_class(stressed: Mapping[str, Forecast], capital: Decimal, risks: list[Risk]) -> tuple[str, str]:
    """HIGH, MEDIUM or LOW, with the reason. No probability of failure is ever given."""
    unmitigated = [r.category for r in risks if r.critical and not r.mitigation.strip()]
    if unmitigated:
        return "HIGH", f"critical risk without mitigation: {', '.join(unmitigated)}"
    for level, limit in (("HIGH", 12), ("MEDIUM", 24)):
        hit = [s for s, f in stressed.items() if f.cash_out_month(capital, limit) is not None]
        if hit:
            return level, f"cash runs out within {limit} months in {', '.join(hit)}"
    return "LOW", "cash lasts 24 months in every stress test"
