"""Research results stored as plain files in dvi/data, loaded into memory once."""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from urllib.parse import urlsplit

DATA = Path(__file__).parent / "data"
INR_PER_AED = 26  # set by the founder on 25 December 2026. A fixed rate, not the market rate


@dataclass(frozen=True)
class Source:
    source_id: str
    organisation: str
    url: str
    is_primary: bool
    grade: str  # A to D. Only A can support a critical claim
    status: str  # APPROVE, HOLD or DENY
    note: str

    def owns(self, url: str) -> bool:
        host, mine = (urlsplit(u).hostname or "" for u in (url, self.url))
        mine = mine.removeprefix("www.")
        return bool(mine) and (host == mine or host.endswith("." + mine))


@cache
def sources() -> dict[str, Source]:
    text = (DATA / "sources.csv").read_text("utf-8")
    return {
        r["source_id"]: Source(r["source_id"], r["organisation"], r["url"], r["is_primary"] == "yes",
                               r["quality_grade"], r["proposed_status"], f"{r['basis']} {r['next_step']}".strip())
        for r in csv.DictReader(text.splitlines())
    }  # fmt: skip


def usable_sources() -> dict[str, Source]:
    return {k: s for k, s in sources().items() if s.status == "APPROVE"}


@cache
def claims() -> list[dict]:
    return json.loads((DATA / "claims.json").read_text("utf-8"))


@cache
def memos() -> dict[str, dict]:
    """Claude's written judgement on each idea, with the claims it leans on."""
    return json.loads((DATA / "memos.json").read_text("utf-8"))


@cache
def scenarios() -> dict[str, str]:
    """Idea files by name, in the order of the number each name starts with."""
    files = sorted((DATA / "scenarios").glob("*.toml"), key=lambda p: int(p.stem.split("-")[0]))
    return {p.stem: p.read_text("utf-8") for p in files}


@cache
def opportunities() -> list[dict]:
    """Every idea found, with Claude's ratings and the claims behind them. Entries are never deleted."""
    return json.loads((DATA / "opportunities.json").read_text("utf-8"))


@cache
def findings() -> dict:
    """Prices, customer problems, disagreements between sources and what the research did not cover."""
    return json.loads((DATA / "findings.json").read_text("utf-8"))


@cache
def runs() -> dict[str, list]:
    """Simulated futures worked out in advance by tools/simulate.py, by the fingerprint of their inputs."""
    return json.loads((DATA / "runs.json").read_text("utf-8"))
