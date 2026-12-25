"""PostgreSQL storage. The rules themselves live in schema.sql."""

from __future__ import annotations

import json
from importlib.resources import files
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb

from . import __version__
from .evaluate import Evaluation
from .gates import GATES, PASS, Evidence
from .idea import canonical_json, profile_dict, sha256
from .inputs import InputError
from .scoring import WEIGHTS

ENGINE = f"engine-{__version__}"


def create_schema(conn: psycopg.Connection) -> None:
    conn.execute(files("dvi").joinpath("schema.sql").read_text("utf-8"))
    with conn.cursor() as cur:
        cur.executemany("INSERT INTO gate VALUES (%s, %s)", list(GATES.items()))
    conn.execute("INSERT INTO actor (actor_id, kind, engine_version) VALUES (%s, 'ENGINE', %s)", (ENGINE, __version__))


def create_run(conn: psycopg.Connection, e: Evaluation, budget_usd: int = 40) -> UUID:
    config = {"weights": WEIGHTS, "gates": GATES, "params": e.params.version, "engine": __version__}
    return conn.execute(
        "INSERT INTO research_run (profile, budget_usd, config_sha256) VALUES (%s, %s, %s) RETURNING run_id",
        (Jsonb(profile_dict(e.idea.profile)), budget_usd, sha256(config)),
    ).fetchone()[0]


def save(conn: psycopg.Connection, e: Evaluation) -> tuple[UUID, list[UUID]]:
    """Store the run and one opportunity per capital case, all or nothing."""
    ids = []
    with conn.transaction():
        run_id = create_run(conn, e)
        for case in e.cases:
            label = "" if case.supplied else f" (illustrative capital AED {case.capital:,.0f})"
            opp = conn.execute(
                "INSERT INTO opportunity (run_id, title) VALUES (%s, %s) RETURNING opportunity_id",
                (run_id, e.idea.name + label),
            ).fetchone()[0]
            ids.append(opp)
            inputs = []
            for scenario, items in e.idea.scenarios.items():
                for name, i in items.items():
                    inputs.append((opp, scenario.upper(), name, i.value, i.unit, i.basis.upper(), _claim_id(name, i)))
            with conn.cursor() as cur:
                cur.executemany(
                    "INSERT INTO assumption (opportunity_id, scenario, name, value, unit, basis, claim_id)"
                    " VALUES (%s, %s, %s, %s, %s, %s, %s)", inputs)  # fmt: skip
            stored = {"inputs": [i[1:] for i in inputs], "capital": case.capital, "start": e.idea.start,
                      "model": e.idea.model, "params": e.params.version}  # fmt: skip
            outputs = {
                "verdict": case.verdict, "risk": case.risk, "score": case.score, "scores": case.scores,
                "stress_ebitda": e.stress_ebitda,
                "cumulative_cash": {s: [r.cumulative_cash for r in f.rows] for s, f in e.forecasts.items()},
            }  # fmt: skip
            conn.execute(
                "INSERT INTO calc_run (opportunity_id, actor_id, inputs_sha256, outputs) VALUES (%s, %s, %s, %s)",
                (opp, ENGINE, sha256(stored), Jsonb(json.loads(canonical_json(outputs)))),
            )
            for g in case.gates:
                conn.execute(
                    "INSERT INTO gate_result (opportunity_id, gate_id, passed, detail) VALUES (%s, %s, %s, %s)",
                    (opp, g.gate_id, g.outcome == PASS, Jsonb({"outcome": g.outcome, "reason": g.reason})),
                )
            if case.verdict == "REJECTED":
                conn.execute("UPDATE opportunity SET state = 'REJECTED' WHERE opportunity_id = %s", (opp,))
    return run_id, ids


def _claim_id(name: str, item) -> UUID | None:
    if not item.claim:
        return None
    try:
        return UUID(item.claim)
    except ValueError:
        raise InputError(f"{name}: '{item.claim}' is not a claim ID from the evidence store") from None


def evidence_for(conn: psycopg.Connection, opportunity_id: UUID) -> Evidence:
    rows = conn.execute(
        "SELECT criticality::text, signal::text, status::text FROM claim_status WHERE opportunity_id = %s",
        (opportunity_id,),
    ).fetchall()
    return Evidence(
        tuple(s for c, _, s in rows if c == "CRITICAL"),
        tuple(sig for _, sig, s in rows if sig and s == "VERIFIED"),
    )


CLAIM_TASK = """
UPDATE task SET state = 'RUNNING', attempt = attempt + 1, lease_owner = %(worker)s,
                lease_until = now() + interval '2 minutes'
 WHERE task_id = (
   SELECT t.task_id FROM task t JOIN research_run r USING (run_id)
    WHERE t.state = 'PENDING' AND t.not_before <= now() AND r.cancelled_at IS NULL
      AND NOT EXISTS (SELECT 1 FROM task_dependency d JOIN task p ON p.task_id = d.depends_on
                       WHERE d.task_id = t.task_id AND p.state NOT IN ('VERIFIED', 'APPROVED'))
    ORDER BY t.deadline, t.task_id LIMIT 1 FOR UPDATE OF t SKIP LOCKED)
RETURNING task_id"""


def claim_task(conn: psycopg.Connection, worker: str) -> UUID | None:
    """Take the next ready task. Two workers can never take the same one."""
    row = conn.execute(CLAIM_TASK, {"worker": worker}).fetchone()
    return row[0] if row else None


def release_expired(conn: psycopg.Connection) -> int:
    """Return tasks to the queue when their worker has stopped renewing the lease."""
    return conn.execute(
        "UPDATE task SET state = 'PENDING', lease_owner = NULL, lease_until = NULL"
        " WHERE state = 'RUNNING' AND lease_until < now()"
    ).rowcount


def complete_task(conn: psycopg.Connection, task_id: UUID, worker: str) -> bool:
    """False when the lease was lost, in which case the result must be discarded."""
    return conn.execute(
        "UPDATE task SET state = 'COMPLETED', lease_owner = NULL, lease_until = NULL"
        " WHERE task_id = %s AND state = 'RUNNING' AND lease_owner = %s AND lease_until >= now()",
        (task_id, worker),
    ).rowcount == 1  # fmt: skip
