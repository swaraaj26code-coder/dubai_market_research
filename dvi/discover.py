"""Ranks every idea in opportunities.json. Ideas are never removed, only ranked again when evidence changes.

The percentage says how well an idea does on eight criteria. It is not a chance of success.
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal

from .scoring import points

CRITERIA = {
    "demand": ("Customer demand", 20),
    "market": ("Market size and growth", 10),
    "whitespace": ("Room left by competitors", 15),
    "profit": ("Revenue and profit", 20),
    "capital": ("Little capital needed", 10),
    "operations": ("Easy to run", 10),
    "scale": ("Room to grow and defend", 10),
    "regulation": ("Rules and licences", 5),
}
WEIGHTS = {k: Decimal(w) for k, (_, w) in CRITERIA.items()}
CLASSES = (
    (85, "Highly Recommended"),
    (70, "Recommended"),
    (55, "Promising – Validate Further"),
    (40, "Exploratory Opportunity"),
    (0, "Low Priority – Keep Under Observation"),
)
UNPROVEN = 50  # most points a criterion can get while no usable claim stands behind it
REJECTED = 54  # most an idea can get when its own forecast says more money would not help
CAPITAL = Decimal(500_000)  # the largest example amount. The points must not move with the reader's own capital
RISKS = ("demand", "competition", "regulation", "money", "delivery", "shock")
RISK = {"LOW": 0, "MEDIUM": 50, "HIGH": 100}
SHORTLIST = 20


def _strength(claim: dict, primary: set[str]) -> int:
    """How much a claim can be trusted: confirmed, from an original source, or second-hand."""
    if claim["supported"] is False or claim["status"] not in ("VERIFIED", "PARTIALLY_VERIFIED"):
        return 0
    if claim["status"] == "VERIFIED":
        return 100
    return 75 if any(e["source_id"] in primary for e in claim["evidence"]) else 50


def _points(idea: dict, card: dict | None) -> dict[str, Decimal]:
    """Claude's ratings from 0 to 100. A forecast, when there is one, replaces the ratings for profit and capital."""
    out = {k: Decimal(idea["ratings"][k]) for k in CRITERIA}
    if card:
        m = {k: card["metrics"][k]["value"] for k in ("contribution_margin", "loss_share", "need")}
        out["profit"] = (points("unit_economics", m["contribution_margin"]) + (1 - m["loss_share"]) * 100) / 2
        out["capital"] = points("capital_efficiency", m["need"] / CAPITAL)
    return out


def _percent(row: dict, weights: Mapping[str, Decimal]) -> int:
    value = round(sum(weights[s["id"]] * s["points"] for s in row["scores"]) / sum(weights.values()))
    return min(value, REJECTED) if row["rejected"] else value


def _order(rows: list[dict], weights: Mapping[str, Decimal]) -> list[str]:
    """Less than one point means nothing, so equal percentages are ordered by how strong the evidence is."""
    return [r["id"] for r in sorted(rows, key=lambda r: (-_percent(r, weights), -r["confidence"], r["id"]))]


def table(ideas: list[dict], claims: list[dict], primary: set[str], cards: list[dict]) -> list[dict]:
    """Every idea with its percentage, class, rank, evidence confidence and risk, best first."""
    trust, card = {c["id"]: _strength(c, primary) for c in claims}, {c["id"]: c for c in cards}
    rows = []
    for idea in ideas:
        mine, scores = card.get(idea["dossier"]), []
        for k, raw in _points(idea, mine).items():
            cited = idea["evidence"].get(k, [])
            usable = max((trust[c] for c in cited), default=0)
            scores.append({"id": k, "claims": cited, "points": raw if usable else min(raw, Decimal(UNPROVEN)),
                           "capped": not usable and raw > UNPROVEN, "trust": usable,
                           "calculated": bool(mine) and k in ("profit", "capital")})  # fmt: skip
        rows.append({k: v for k, v in idea.items() if k not in ("ratings", "evidence")} | {
            "scores": scores,
            "rejected": bool(mine) and mine["cases"][-1]["recommendation"] == "REJECT",
            "confidence": sum(WEIGHTS[s["id"]] * s["trust"] for s in scores) / 100,
            "risk": Decimal(sum(RISK[idea["risks"][r]] for r in RISKS)) / len(RISKS),
        })  # fmt: skip
    # The same order with each weight halved and raised by half shows how firm a rank is.
    changed = [WEIGHTS | {k: w * f} for k, w in WEIGHTS.items() for f in (Decimal("0.5"), Decimal("1.5"))]
    orders = [_order(rows, w) for w in (WEIGHTS, *changed)]
    place = [{i: n for n, i in enumerate(o, start=1)} for o in orders]
    for r in rows:
        ranks = [p[r["id"]] for p in place]
        r["percent"] = _percent(r, WEIGHTS)
        r["class"] = next(name for floor, name in CLASSES if r["percent"] >= floor)
        r["rank"], r["rank_best"], r["rank_worst"] = ranks[0], min(ranks), max(ranks)
    rows.sort(key=lambda r: r["rank"])
    # The shortlist takes only ideas whose demand rests on at least one claim.
    listed = [r["id"] for r in rows if r["scores"][0]["trust"]][:SHORTLIST]
    return [r | {"shortlist": r["id"] in listed} for r in rows]
