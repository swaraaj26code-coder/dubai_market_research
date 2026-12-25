"""Checks that need no AI, and the rules that turn evidence into a status (docs/08-verification-strategy.md)."""

from __future__ import annotations

import re
from datetime import date, timedelta
from decimal import Decimal
from difflib import SequenceMatcher

from .gates import Evidence
from .stored import Source
from .tax import load_params

# Days a source stays usable, by type of claim. Statistics and surveys count from publication, the rest from reading.
MAX_AGE = {"LAW": 30, "FEE": 90, "PRICE": 30, "QUOTE": 90, "STATISTIC": 730, "MARKET": 730, "OPINION": 730,
           "OTHER": 730}  # fmt: skip
FROM_PUBLICATION = ("STATISTIC", "MARKET", "OPINION")
ALWAYS_CRITICAL = ("LAW", "FEE")
PAID = ("MARKET_TRANSACTION", "OWN_TRANSACTION")

_NUMBER = re.compile(r"(\d[\d,]*(?:\.\d+)?)(?:\s*(million|billion|thousand|mn|bn|m|k)\b)?", re.IGNORECASE)
_SCALE = {"thousand": 3, "k": 3, "million": 6, "mn": 6, "m": 6, "billion": 9, "bn": 9}


def squash(text: str) -> str:
    """Same text whatever the spacing or style of quote marks."""
    text = text.translate({0x2018: "'", 0x2019: "'", 0x201C: '"', 0x201D: '"', 0x00AD: None, 0x200B: None})
    return " ".join(re.sub("[\ue000-\uf8ff]", "", text).split())  # PDF fonts leave invisible private characters


def numbers(text: str) -> set[Decimal]:
    out = set()
    for digits, scale in _NUMBER.findall(text):
        out.add(Decimal(digits.replace(",", "")).scaleb(_SCALE.get(scale.lower(), 0)).normalize())
    return out


def quote_problem(excerpt: str, page: str) -> str | None:
    if not excerpt.strip():
        return "no quote was given"
    return None if squash(excerpt) in squash(page) else "the quote is not on the page word for word"


def number_problem(text: str, value: str | None, excerpt: str) -> str | None:
    wanted = numbers(text) | (numbers(value) if value else set())
    if absent := wanted - numbers(excerpt):
        return f"not in the quote: {', '.join(sorted(f'{n:,f}' for n in absent))}"
    return None


def _same_origin(a: dict, b: dict, sources: dict[str, Source], has_number: bool) -> bool:
    """True when two items may trace back to one original. When in doubt they are treated as one."""
    name_a, name_b = (sources[e["source_id"]].organisation.casefold() for e in (a, b))
    first, second = (a["original"] or "").casefold().strip(), (b["original"] or "").casefold().strip()
    return (
        a["source_id"] == b["source_id"]
        or bool(first and (first == second or name_b in first))
        or bool(second and name_a in second)
        or SequenceMatcher(None, squash(a["excerpt"]), squash(b["excerpt"])).ratio() >= 0.8
        or (has_number and not a["method"] and not b["method"])
    )


def independent(items: list[dict], sources: dict[str, Source], has_number: bool) -> int:
    groups: list[list[dict]] = []
    for item in items:
        linked = [g for g in groups if any(_same_origin(item, other, sources, has_number) for other in g)]
        groups = [g for g in groups if g not in linked] + [[item, *(e for g in linked for e in g)]]
    return len(groups)


def _stale(claim: dict, e: dict, today: date) -> bool:
    stamp = e["published_on"] if claim["kind"] in FROM_PUBLICATION else e["fetched_on"]
    if claim["kind"] in ("PRICE", "QUOTE") and e["published_on"]:
        stamp = min(e["published_on"], e["fetched_on"])
    return bool(stamp) and date.fromisoformat(stamp) < today - timedelta(days=MAX_AGE[claim["kind"]])


def status(claim: dict, evidence: list[dict], sources: dict[str, Source], today: date) -> tuple[str, str]:
    """Status and the reason for it. `sources` holds only sources that are approved now. First match wins."""
    usable = [e for e in evidence if e["source_id"] in sources]
    if not usable:
        return "UNVERIFIED", "its source is no longer approved" if evidence else "it has no evidence"
    if claim["reviewed_by"] and not claim["supported"]:
        return "UNVERIFIED", f"{claim['reviewed_by']} checked it and the source does not support it"
    judged = [e for e in usable if e["stance"] in ("SUPPORTS", "CONTRADICTS", "REPLACED")]
    if not judged:
        waiting = any(e["stance"] is None for e in usable)
        return "UNVERIFIED", "not checked yet" if waiting else "the quote does not clearly support it"

    primary = lambda e: sources[e["source_id"]].is_primary  # noqa: E731
    fresh = [e for e in judged if not _stale(claim, e, today)]
    if any(e["stance"] == "REPLACED" and primary(e) for e in fresh):
        return "OUTDATED", "an official or original source shows it has been replaced"
    if not fresh:
        return "OUTDATED", "the source is older than allowed for this type of claim"
    supports = [e for e in fresh if e["stance"] == "SUPPORTS"]
    against = [e for e in fresh if e["stance"] != "SUPPORTS"]
    if any(primary(e) for e in against):
        return "CONTRADICTED", "an official or original source disagrees"
    if against and not any(primary(e) for e in supports):
        return "CONTRADICTED", "another source disagrees and no original source supports it"

    exact = [e for e in supports if e["geography"] == claim["geography"]]
    if not exact:
        return "PARTIALLY_VERIFIED", "the evidence is about a different area"
    if claim["kind"] in FROM_PUBLICATION and not any(e["published_on"] for e in exact):
        return "PARTIALLY_VERIFIED", "the publication date is unknown"
    if claim["kind"] == "MARKET" and not claim["method"]:
        return "PARTIALLY_VERIFIED", "the source does not say how the figure was calculated"
    if claim["criticality"] == "CRITICAL":
        if not any(primary(e) and sources[e["source_id"]].grade == "A" for e in exact):
            return "PARTIALLY_VERIFIED", "a critical claim needs an official or first-party source"
        if not claim["reviewed_by"]:
            return "PARTIALLY_VERIFIED", "waiting for a person to confirm it"
        return "VERIFIED", f"original source, confirmed by {claim['reviewed_by']}"
    if any(primary(e) for e in exact):
        return "VERIFIED", "supported by an original source"
    if independent(exact, sources, bool(claim["value"] or numbers(claim["text"]))) >= 2:
        return "VERIFIED", "supported by two independent sources"
    return "PARTIALLY_VERIFIED", "only one independent secondary source"


def confidence(claim: dict, evidence: list[dict], sources: dict[str, Source], result: str) -> str:
    if result != "VERIFIED":
        return "LOW"
    again = any(e["found_by"] == "second search" and e["stance"] == "SUPPORTS" and e["source_id"] in sources
                for e in evidence)  # fmt: skip
    return "HIGH" if again else "MEDIUM"


def comparable_price(claim: dict) -> str | None:
    """Price in AED without VAT, or None when the currency or VAT treatment is unknown."""
    if claim["kind"] not in ("PRICE", "QUOTE", "FEE") or claim["value"] is None or claim["vat"] == "UNSTATED":
        return None
    if claim["unit"] not in ("AED", "USD"):
        return None
    p = load_params()
    value = Decimal(claim["value"]) * (p["usd_to_aed"] if claim["unit"] == "USD" else 1)
    return f"{value / (1 + p['vat_rate']) if claim['vat'] == 'INCLUDED' else value:.2f}"


def overview(claims: list[dict], sources: dict[str, Source], reviews: dict[str, dict], today: date) -> list[dict]:
    """Every claim with its status, reason and confidence. `reviews` holds what a person confirmed or rejected."""
    out = []
    for c in claims:
        r = reviews.get(c["id"])
        c = c | {"reviewed_by": r["by"] if r else None, "supported": r["supported"] if r else None}
        result, reason = status(c, c["evidence"], sources, today)
        out.append(c | {"status": result, "status_reason": reason, "aed_without_vat": comparable_price(c),
                        "confidence": confidence(c, c["evidence"], sources, result)})  # fmt: skip
    return out


def summary(claims: list[dict]) -> Evidence:
    """What the rejection gates and the demand score need."""
    pick = lambda level: tuple(c["status"] for c in claims if c["criticality"] == level)  # noqa: E731
    signals = tuple(c["signal"] for c in claims if c["signal"] and c["status"] == "VERIFIED")
    return Evidence(pick("CRITICAL"), signals, material_statuses=pick("MATERIAL"))
