"""The web app: reads the stored research, applies your own checks and runs the calculations. No AI, no database."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import discover, invest, stored
from .check import overview, summary
from .evaluate import Evaluation, evaluate
from .export import workbook
from .idea import Idea, parse
from .inputs import InputError

app = FastAPI(title="Dubai Venture Intelligence", docs_url=None, redoc_url=None, openapi_url=None)
STATIC = Path(__file__).with_name("static")
app.mount("/static", StaticFiles(directory=STATIC))


@app.exception_handler(InputError)
def refused(_request: Request, e: InputError) -> JSONResponse:
    return JSONResponse({"detail": str(e)}, 400)


class Review(BaseModel):
    by: Annotated[str, Field(min_length=1, max_length=100)]
    supported: bool


class Checks(BaseModel):
    """Kept in the browser and sent with each request, so the server has nothing to remember."""

    reviews: Annotated[dict[str, Review], Field(max_length=500)] = {}
    capital: Annotated[Decimal, Field(ge=0, le=1_000_000_000)] | None = None


Changes = Annotated[dict[str, Annotated[Decimal, Field(ge=-1, le=1_000_000_000)]], Field(max_length=200)]


class Run(Checks):
    scenario: str
    changes: Changes = {}  # your own numbers, for example {"base.price": 900}


class Plan(Checks):
    amounts: Annotated[dict[str, Annotated[Decimal, Field(ge=0, le=1_000_000_000)]], Field(min_length=1, max_length=50)]


def plain(data: dict) -> dict:
    """Exact decimals become ordinary numbers for the page."""
    return jsonable_encoder(data, custom_encoder={Decimal: float})


def checked_claims(body: Checks) -> list[dict]:
    reviews = {k: r.model_dump() for k, r in body.reviews.items()}
    return overview(stored.claims(), stored.usable_sources(), reviews, date.today())


def weak_inputs(idea: Idea, claims: list[dict]) -> list[str]:
    """Inputs called evidence must match their claim. Returns those whose claim is not verified yet."""
    known, bad, weak = {c["id"]: c for c in claims}, [], []
    for name, i in ((n, i) for inputs in idea.scenarios.values() for n, i in inputs.items() if i.basis == "evidence"):
        c = known.get(i.claim)
        if not c:
            bad.append(f"{name}: there is no claim {i.claim} for this business")
        elif c["status"] == "CONTRADICTED" or any(e["stance"] == "REPLACED" for e in c["evidence"]):
            bad.append(f"{name}: claim {i.claim} is wrong or out of date, so it cannot be used")
        elif not i.note and (c["value"] is None or i.value != Decimal(c["value"])):
            bad.append(f"{name}: claim {i.claim} says {c['value']}. Add a note that explains the difference")
        elif c["status"] != "VERIFIED":
            weak.append(f"{name} ({i.claim})")
    if bad:
        raise InputError("\n".join(dict.fromkeys(bad)))
    return list(dict.fromkeys(weak))


def run(
    scenario: str, body: Checks, changes: dict[str, Decimal] | None = None
) -> tuple[Evaluation, list[dict], list[str]]:
    if scenario not in stored.scenarios():
        raise InputError(f"There is no scenario called {scenario}")
    idea = parse(stored.scenarios()[scenario], changes)
    if body.capital is not None:
        idea = replace(idea, profile=replace(idea.profile, capital_aed=body.capital))
    claims = [c for c in checked_claims(body) if scenario in c["scenarios"]]
    weak = weak_inputs(idea, claims)
    return evaluate(idea, summary(claims)), claims, weak


def idea_card(key: str, e: Evaluation, claims: list[dict]) -> dict:
    about = stored.scenarios()[key].splitlines()[0].removeprefix("# ")
    return invest.card(key, about, e, claims, stored.memos()[key])


@app.get("/")
def home() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.post("/api/overview")
def show(body: Checks) -> dict:
    """Everything the lists need: dossiers with their metrics, every idea ranked, findings, claims and sources."""
    ideas, claims = [idea_card(key, *run(key, body)[:2]) for key in stored.scenarios()], checked_claims(body)
    primary = {s.source_id for s in stored.sources().values() if s.is_primary}
    criteria = [{"id": k, "label": label, "weight": w} for k, (label, w) in discover.CRITERIA.items()]
    sources = [{"id": s.source_id, "organisation": s.organisation, "url": s.url, "status": s.status, "note": s.note,
                "primary": s.is_primary} for s in stored.sources().values()]  # fmt: skip
    return plain({"ideas": ideas, "claims": claims, "sources": sources, "findings": stored.findings(),
                  "opportunities": discover.table(stored.opportunities(), claims, primary, ideas), "criteria": criteria,
                  "classes": [name for _, name in discover.CLASSES], "inr_per_aed": stored.INR_PER_AED})  # fmt: skip


@app.post("/api/idea")
def one(body: Run) -> dict:
    e, claims, weak = run(body.scenario, body, body.changes)
    return plain(idea_card(body.scenario, e, claims) | invest.detail(e) | {"weak": weak})


@app.post("/api/allocate")
def allocate(body: Plan) -> dict:
    return plain({key: invest.allocate(run(key, body)[0], amount) for key, amount in body.amounts.items()})


@app.post("/api/model.xlsx")
def model(body: Run) -> Response:
    e, claims, _ = run(body.scenario, body, body.changes)
    data = workbook(e, idea_card(body.scenario, e, claims), invest.detail(e), claims, stored.sources())
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
