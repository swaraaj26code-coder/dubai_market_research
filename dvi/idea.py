"""Load a founder profile and a business idea from a TOML file."""

from __future__ import annotations

import hashlib
import json
import re
import tomllib
from collections.abc import Mapping
from dataclasses import asdict, dataclass, fields
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .gates import RISK_CATEGORIES, Risk
from .inputs import DRIVERS, MODEL_INPUTS, SCENARIOS, Input, InputError, Inputs, check
from .scoring import RATED
from .stress import STRESSES

ILLUSTRATIVE_CAPITAL = (Decimal(50_000), Decimal(150_000), Decimal(500_000))


@dataclass(frozen=True)
class Profile:
    """Research profile. None means not supplied, and is reported as such."""

    geography: str = "DUBAI"
    customers: str | None = None
    sectors: str | None = None
    capital_aed: Decimal | None = None
    residency: str | None = None
    visa_status: str | None = None
    operating_model: str | None = None
    horizon_years: int | None = None
    risk_appetite: str | None = None
    target_return: str | None = None
    hours_per_week: int | None = None

    def missing(self) -> list[str]:
        return [f.name for f in fields(self) if getattr(self, f.name) is None]

    def capital_cases(self) -> list[tuple[Decimal, bool]]:
        """Capital to test, and whether it was supplied by the founder."""
        if self.capital_aed is not None:
            return [(self.capital_aed, True)]
        return [(c, False) for c in ILLUSTRATIVE_CAPITAL]


@dataclass(frozen=True)
class Idea:
    name: str
    model: str
    start: tuple[int, int]
    licensable: bool | None
    profile: Profile
    scenarios: dict[str, Inputs]
    ratings: dict[str, Decimal]
    risks: list[Risk]


def canonical_json(data: object) -> str:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), default=str)


def sha256(data: object) -> str:
    return hashlib.sha256(canonical_json(data).encode()).hexdigest()


def profile_dict(profile: Profile) -> dict:
    return json.loads(canonical_json(asdict(profile)))


def _number(name: str, raw: object) -> Decimal:
    if isinstance(raw, bool) or not isinstance(raw, int | Decimal | str):
        raise InputError(f"{name}: '{raw}' is not a number")
    try:
        value = Decimal(raw)
    except InvalidOperation:
        raise InputError(f"{name}: '{raw}' is not a number") from None
    if not value.is_finite():
        raise InputError(f"{name}: '{raw}' is not a finite number")
    return value


def _inputs(raw: dict) -> Inputs:
    out = {}
    for name, item in raw.items():
        if not isinstance(item, dict) or not {"value", "unit", "basis"} <= set(item):
            raise InputError(f'{name}: write it as {{ value = ..., unit = "...", basis = "..." }}')
        if extra := set(item) - {"value", "unit", "basis", "claim", "note"}:
            raise InputError(f"{name}: unknown field {', '.join(sorted(extra))}")
        out[name] = Input(
            _number(name, item["value"]), item["unit"], item["basis"], item.get("claim"), item.get("note")
        )
    return out


def parse(text: str, changes: Mapping[str, Decimal] | None = None) -> Idea:
    """`changes` replaces inputs, for example {"base.price": 900}, and marks them as the founder's own."""
    try:
        raw = tomllib.loads(text, parse_float=Decimal)
    except tomllib.TOMLDecodeError as e:
        raise InputError(f"the file is not valid TOML: {e}") from None
    if extra := set(raw) - {"name", "model", "start", "licensable", "profile", "inputs", "ratings", "risks"}:
        raise InputError(f"unknown section: {', '.join(sorted(extra))}")
    for key in ("name", "model", "start", "inputs"):
        if key not in raw:
            raise InputError(f"missing: {key}")
    model = raw["model"]
    if model not in MODEL_INPUTS:
        raise InputError(f"unknown model '{model}', use one of {', '.join(MODEL_INPUTS)}")
    if not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", str(raw["start"])):
        raise InputError("start must look like 2027-01")

    for path, value in (changes or {}).items():
        scenario, _, name = path.partition(".")
        if name not in raw["inputs"].get(scenario, {}):
            raise InputError(f"there is no input called {path}")
        unit = raw["inputs"][scenario][name]["unit"]
        raw["inputs"][scenario][name] = {"value": value, "unit": unit, "basis": "founder_input", "note": "your figure"}

    known = {f.name for f in fields(Profile)}
    profile = dict(raw.get("profile", {}))
    if extra := set(profile) - known:
        raise InputError(f"unknown profile field: {', '.join(sorted(extra))}")
    if "capital_aed" in profile:
        profile["capital_aed"] = _number("capital_aed", profile["capital_aed"])
        if profile["capital_aed"] < 0:
            raise InputError("capital_aed cannot be negative")

    if extra := set(raw["inputs"]) - set(SCENARIOS):
        raise InputError(f"unknown scenario: {', '.join(sorted(extra))}")
    base = _inputs(raw["inputs"].get("base", {}))
    scenarios = {}
    for scenario in SCENARIOS:
        own = _inputs(raw["inputs"].get(scenario, {}))
        if absent := [d for d in DRIVERS[model] if d not in own]:
            raise InputError(f"{scenario} scenario must state its own: {', '.join(absent)}")
        scenarios[scenario] = base | own
        check(model, scenario, scenarios[scenario])

    ratings = {n: _number(n, v) for n, v in raw.get("ratings", {}).items()}
    for name, value in ratings.items():
        if name not in RATED or not 0 <= value <= 100:
            raise InputError(f"rating '{name}' must be one of {', '.join(RATED)}, from 0 to 100")

    risks = []
    for item in raw.get("risks", []):
        try:
            risk = Risk(**item)
        except TypeError as e:
            raise InputError(f"risk entry: {e}") from None
        if risk.category not in RISK_CATEGORIES:
            raise InputError(f"unknown risk category '{risk.category}'")
        if risk.likelihood not in ("LOW", "MEDIUM", "HIGH", "NOT_RATED"):
            raise InputError(f"likelihood must be LOW, MEDIUM or HIGH, not '{risk.likelihood}'")
        if risk.stress is not None and risk.stress not in {s.id for s in STRESSES}:
            raise InputError(f"unknown stress test '{risk.stress}'")
        risks.append(risk)

    licensable = raw.get("licensable")
    if licensable is not None and not isinstance(licensable, bool):
        raise InputError("licensable must be true or false. Leave it out if it is not confirmed")
    year, month = str(raw["start"]).split("-")
    return Idea(raw["name"], model, (int(year), int(month)), licensable, Profile(**profile), scenarios, ratings, risks)


def load(path: str | Path) -> Idea:
    return parse(Path(path).read_text("utf-8"))
