"""Attractiveness score and ranking stability. Never merged with risk class or evidence confidence."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal as D

WEIGHTS = {
    "verified_demand": D(20), "unmet_demand": D(15), "unit_economics": D(20), "capital_efficiency": D(10),
    "acquisition": D(10), "regulation_operations": D(10), "differentiation": D(5), "scalability": D(5),
    "execution": D(5),
}  # fmt: skip
# Metric value that scores 0, and the value that scores 100.
ANCHORS = {
    "verified_demand": (D(1), D(5)),  # reachable volume / break-even volume
    "unit_economics": (D("0.10"), D("0.60")),  # contribution before acquisition / net revenue
    "capital_efficiency": (D(1), D("0.2")),  # peak funding need / available capital
    "acquisition": (D(18), D(3)),  # months to recover acquisition cost
    "regulation_operations": (D(26), D(2)),  # weeks to licence
    "scalability": (D(1), D("0.1")),  # extra fixed cost per doubling of volume
}
RATED = ("unmet_demand", "differentiation", "execution")  # 0 to 100, given by a person against the rubric
DEMAND_CAP = {
    "COMPLAINT": D(25), "SEARCH_INTEREST": D(35), "STATED_INTENT": D(50),
    "MARKET_TRANSACTION": D(75), "OWN_TRANSACTION": D(100),
}  # fmt: skip


def points(criterion: str, metric: D) -> D:
    zero, full = ANCHORS[criterion]
    return max(D(0), min(D(100), (metric - zero) / (full - zero) * 100))


def demand_points(ratio: D | None, verified_signals: tuple[str, ...]) -> D | None:
    """None when no demand signal is verified, because a missing score is not a zero."""
    if ratio is None or not verified_signals:
        return None
    return min(points("verified_demand", ratio), max(DEMAND_CAP[s] for s in verified_signals))


def total(scores: Mapping[str, D | None], weights: Mapping[str, D] = WEIGHTS) -> D | None:
    """Weighted score out of 100, or None if any criterion is missing."""
    if set(weights) != set(WEIGHTS) or any(w < 0 for w in weights.values()) or not sum(weights.values()):
        raise ValueError("weights must cover all nine criteria, with no negative value")
    if any(scores.get(c) is None for c in weights):
        return None
    return sum(weights[c] * scores[c] for c in weights) / sum(weights.values())


@dataclass(frozen=True)
class Ranked:
    name: str
    score: D
    rank: int  # equal scores share a rank
    tied: bool
    unstable_when: tuple[str, ...]  # weight changes that move this opportunity


def _ranks(scores: Mapping[str, D]) -> dict[str, int]:
    return {n: 1 + sum(other > s for other in scores.values()) for n, s in scores.items()}


def rank(
    opportunities: Mapping[str, Mapping[str, D | None]], weights: Mapping[str, D] = WEIGHTS
) -> tuple[list[Ranked], list[str]]:
    """Ranked opportunities, and the names that need review because a criterion is missing."""
    totals = {n: total(s, weights) for n, s in opportunities.items()}
    review = [n for n, t in totals.items() if t is None]
    scored = {n: t for n, t in totals.items() if t is not None}
    base, moved = _ranks(scored), {n: [] for n in scored}
    for criterion in weights:
        for factor, label in ((D("0.5"), "halved"), (D("1.5"), "raised by half")):
            changed = dict(weights) | {criterion: weights[criterion] * factor}
            for n, r in _ranks({n: total(opportunities[n], changed) for n in scored}).items():
                if r != base[n]:
                    moved[n].append(f"{criterion} {label}")
    ranked = [
        Ranked(n, s, base[n], sum(r == base[n] for r in base.values()) > 1, tuple(moved[n])) for n, s in scored.items()
    ]
    return sorted(ranked, key=lambda r: r.rank), review
