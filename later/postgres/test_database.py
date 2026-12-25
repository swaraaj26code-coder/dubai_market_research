"""The database rules, on a real PostgreSQL server."""

import threading
from datetime import date
from decimal import Decimal as D

import pytest

psycopg = pytest.importorskip("psycopg")

from dvi import db  # noqa: E402
from dvi.evaluate import evaluate  # noqa: E402

H = "a" * 64


class Store:
    """Short helpers for building test data."""

    def __init__(self, conn):
        self.c = conn
        conn.execute(
            "INSERT INTO actor VALUES ('ana','HUMAN',null,null,null),"
            " ('res','MODEL','m','p1',null), ('ver','MODEL','m','v1',null)"
        )
        conn.execute(
            "INSERT INTO source (source_id, organisation, url, is_primary, access_method, permission, terms_checked_on,"
            " reviewed_by, may_store_copy, max_excerpt_chars, retention_days) VALUES"
            " ('S1','MoF','u',true,'web','APPROVED','2026-12-25','ana',true,300,365),"
            " ('S2','News A','u',false,'web','APPROVED','2026-12-25','ana',false,50,null),"
            " ('S3','News B','u',false,'web','APPROVED','2026-12-25','ana',false,300,null)")  # fmt: skip
        conn.execute(
            "INSERT INTO source (source_id, organisation, url, is_primary, access_method)"
            " VALUES ('S9','Reddit','u',true,'api')"
        )
        self.run = self.one(
            "INSERT INTO research_run (profile, budget_usd, config_sha256) VALUES ('{}', 10, %s) RETURNING run_id", H
        )
        self.opp = self.opportunity()

    def one(self, sql, *args):
        row = self.c.execute(sql, args).fetchone()
        return row[0] if row else None

    def opportunity(self):
        return self.one("INSERT INTO opportunity (run_id, title) VALUES (%s, 't') RETURNING opportunity_id", self.run)

    def snapshot(self, source, key=None):
        return self.one("INSERT INTO snapshot (run_id, source_id, url, content_sha256, object_key)"
                        " VALUES (%s,%s,'u',%s,%s) RETURNING snapshot_id",
                        self.run, source, H, key)  # fmt: skip

    def claim(self, criticality="MATERIAL", signal=None):
        return self.one("INSERT INTO claim (run_id, opportunity_id, claim_text, geography, methodology, "
                        " criticality, stated_by, signal)"
                        " VALUES (%s,%s,'c','UAE','m',%s,'res',%s) RETURNING claim_id",
                        self.run, self.opp, criticality, signal)  # fmt: skip

    def group(self):
        return self.one("INSERT INTO independence_group (original_source) VALUES ('o') RETURNING group_id")

    def evidence(self, claim, source, group, excerpt="q", stance="SUPPORTS"):
        self.c.execute("INSERT INTO evidence (claim_id, snapshot_id, group_id, excerpt, stance)"
                       " VALUES (%s,%s,%s,%s,%s)",
                       (claim, self.snapshot(source), group, excerpt, stance))  # fmt: skip

    def verify(self, claim, actor="ver", result="VERIFIED"):
        self.c.execute(
            "INSERT INTO verification (claim_id, actor_id, result, confidence, checks) VALUES (%s,%s,%s,'HIGH','{}')",
            (claim, actor, result),
        )

    def gates(self, passed=True, skip=()):
        for g in db.GATES:
            if g not in skip:
                self.c.execute(
                    "INSERT INTO gate_result (opportunity_id, gate_id, passed, detail) VALUES (%s,%s,%s,'{}')",
                    (self.opp, g, passed),
                )

    def approve(self, by="ana", opp=None):
        self.c.execute(
            "UPDATE opportunity SET state='APPROVED', approved_by=%s WHERE opportunity_id=%s", (by, opp or self.opp)
        )

    def verified_critical(self):
        c = self.claim("CRITICAL", "MARKET_TRANSACTION")
        self.evidence(c, "S1", self.group())
        self.verify(c)
        return c

    def task(self, key):
        return self.one(
            "INSERT INTO task (run_id, kind, deadline, idempotency_key)"
            " VALUES (%s,'r',now()+interval '1 hour',%s) RETURNING task_id",
            self.run,
            key,
        )

    def state(self, task):
        return self.one("SELECT state::text FROM task WHERE task_id=%s", task)


@pytest.fixture
def s(conn):
    return Store(conn)


def refused(text):
    return pytest.raises(psycopg.Error, match=text)


# --- Sources and evidence


def test_source_rules(s):
    with refused("check constraint"):
        s.c.execute("UPDATE source SET permission='APPROVED' WHERE source_id='S9'")
    with refused("collection refused"):
        s.snapshot("S9")
    with refused("stored copy"):
        s.snapshot("S2", "k")
    snap = s.snapshot("S1", "k")
    assert s.one("SELECT delete_after FROM snapshot WHERE snapshot_id=%s", snap) > date.today()
    s.c.execute("UPDATE source SET permission='REVOKED' WHERE source_id='S1'")
    with refused("REVOKED"):
        s.snapshot("S1")


def test_claim_and_excerpt_rules(s):
    with refused("check constraint"):
        s.c.execute(
            "INSERT INTO claim (run_id, claim_text, value, geography, methodology, criticality, stated_by)"
            " VALUES (%s,'c',5,'UAE','m','CONTEXT','res')",
            (s.run,),
        )
    with refused("allows 50"):
        s.evidence(s.claim(), "S2", s.group(), "x" * 51)


def test_verified_needs_independent_support(s):
    c, g = s.claim(), s.group()
    with refused("needs one primary"):
        s.verify(c)
    s.evidence(c, "S2", g)
    s.evidence(c, "S3", g)  # a copy of the same report
    with refused("two independent"):
        s.verify(c)
    s.evidence(c, "S3", s.group())
    with refused("own claim"):
        s.verify(c, "res")
    s.verify(c)
    assert s.c.execute(
        "SELECT status::text, independent_support FROM claim_status WHERE claim_id=%s", (c,)
    ).fetchone() == ("VERIFIED", 2)


def test_critical_claim_needs_primary_source_and_blogs_cannot_veto_it(s):
    c = s.claim("CRITICAL")
    s.evidence(c, "S2", s.group())
    s.evidence(c, "S3", s.group())
    with refused("primary source"):
        s.verify(c)
    s.evidence(c, "S1", s.group())
    s.evidence(c, "S2", s.group(), stance="CONTRADICTS")
    s.verify(c)
    s.evidence(c, "S1", s.group(), stance="CONTRADICTS")
    with refused("contradicting"):
        s.verify(c)


def test_claim_without_verification_is_unverified(s):
    assert s.one("SELECT status::text FROM claim_status WHERE claim_id=%s", s.claim()) == "UNVERIFIED"


# --- Approval


def test_approval_needs_gates_claims_and_a_person(s):
    with refused("no critical claims"):
        s.approve()
    critical = s.claim("CRITICAL")
    with refused("7 rejection gate"):
        s.approve()
    s.gates(skip=("RG-7",))
    with refused("1 rejection gate"):
        s.approve()
    s.gates(passed=False)
    with refused("7 rejection gate"):
        s.approve()
    s.gates()
    with refused("critical claim"):
        s.approve()
    s.evidence(critical, "S1", s.group())
    s.verify(critical)
    with refused("human"):
        s.approve("ver")
    with refused("human"):
        s.approve(None)
    s.approve()


def test_approval_refused_when_no_gates_exist(s):
    s.verified_critical()
    s.c.execute("DELETE FROM gate")
    with refused("no rejection gates"):
        s.approve()


def test_history_is_append_only(s):
    s.verified_critical()
    s.gates()
    s.c.execute("INSERT INTO audit_event (actor_id, action, target) VALUES ('ana','x','y')")
    s.c.execute(
        "INSERT INTO calc_run (opportunity_id, actor_id, inputs_sha256, outputs) VALUES (%s,%s,%s,'{}')",
        (s.opp, db.ENGINE, H),
    )
    for table, column in (
        ("verification", "confidence='LOW'"),
        ("gate_result", "passed=true"),
        ("audit_event", "action='z'"),
        ("calc_run", "outputs='{}'"),
    ):
        for sql in (f"DELETE FROM {table}", f"UPDATE {table} SET {column}", f"TRUNCATE {table}"):
            with refused("append-only"):
                s.c.execute(sql)


def test_evidence_assumption_needs_a_claim(s):
    with refused("check constraint"):
        s.c.execute(
            "INSERT INTO assumption (opportunity_id, scenario, name, value, unit, basis)"
            " VALUES (%s,'BASE','cac',1,'AED','EVIDENCE')",
            (s.opp,),
        )


# --- Runs and tasks


def test_run_settings_and_budget(s):
    with refused("frozen"):
        s.c.execute("UPDATE research_run SET profile='{\"capital\": 1}'")
    with refused("frozen"):
        s.c.execute("UPDATE research_run SET budget_usd=1000")
    s.c.execute("UPDATE research_run SET committed_usd=9")
    with refused("within_budget"):
        s.c.execute("UPDATE research_run SET committed_usd=committed_usd+2")


def test_task_life_cycle(s):
    first, second = s.task("a"), s.task("b")
    s.c.execute("INSERT INTO task_dependency VALUES (%s,%s)", (second, first))
    with refused("unique"):
        s.task("a")
    assert db.claim_task(s.c, "w1") == first
    assert db.claim_task(s.c, "w2") is None  # the second waits for the first
    with refused("cannot move"):
        s.c.execute("UPDATE task SET state='APPROVED' WHERE task_id=%s", (first,))
    assert db.release_expired(s.c) == 0
    s.c.execute("UPDATE task SET lease_until=now()-interval '1 second' WHERE task_id=%s", (first,))
    assert not db.complete_task(s.c, first, "w1")  # lease ran out
    assert db.release_expired(s.c) == 1
    assert db.claim_task(s.c, "w2") == first
    assert not db.complete_task(s.c, first, "w1")  # late result from the frozen worker
    assert db.complete_task(s.c, first, "w2")
    assert s.one("SELECT attempt FROM task WHERE task_id=%s", first) == 2
    s.c.execute("UPDATE task SET state='VERIFIED' WHERE task_id=%s", (first,))
    assert db.claim_task(s.c, "w1") == second


def test_retry_wait_is_respected(s):
    t = s.task("a")
    s.c.execute("UPDATE task SET not_before=now()+interval '1 minute' WHERE task_id=%s", (t,))
    assert db.claim_task(s.c, "w") is None


def test_saved_step_is_kept_once(s):
    t = s.task("a")
    s.c.execute("INSERT INTO step_result VALUES ('k', %s, '{}')", (t,))
    with refused("unique"):
        s.c.execute("INSERT INTO step_result VALUES ('k', %s, '{}')", (t,))


def test_cancelled_run_starts_nothing(s):
    t = s.task("a")
    s.c.execute("UPDATE research_run SET cancelled_at=now()")
    assert db.claim_task(s.c, "w") is None
    with refused("cancelled"):
        s.c.execute("UPDATE task SET state='RUNNING', lease_owner='w', lease_until=now() WHERE task_id=%s", (t,))
    s.c.execute("UPDATE task SET state='REJECTED', reason='CANCELLED' WHERE task_id=%s", (t,))
    with refused("cannot move"):
        s.c.execute("UPDATE task SET state='PENDING' WHERE task_id=%s", (t,))


def test_two_open_transactions_take_different_tasks(s, db_url):
    """The case the embedded database could not test."""
    tasks = {s.task("a"), s.task("b")}
    with psycopg.connect(db_url) as one, psycopg.connect(db_url) as two:
        taken = {db.claim_task(one, "w1"), db.claim_task(two, "w2")}  # neither has committed
        assert taken == tasks
        assert db.claim_task(two, "w2") is None


def test_many_workers_never_share_a_task(s, db_url):
    expected = {s.task(str(i)) for i in range(40)}
    taken, errors, start = [], [], threading.Barrier(6)

    def work(name):
        try:
            with psycopg.connect(db_url, autocommit=True) as c:
                start.wait(10)
                while t := db.claim_task(c, name):
                    taken.append(t)
        except Exception as e:  # noqa: BLE001
            errors.append(e)

    threads = [threading.Thread(target=work, args=(f"w{i}",)) for i in range(6)]
    [t.start() for t in threads]
    [t.join(30) for t in threads]
    assert not errors
    assert len(taken) == 40 and set(taken) == expected


# --- Saving an evaluation


def test_save_evaluation(conn, shop):
    e = evaluate(shop)
    run_id, ids = db.save(conn, e)
    assert len(ids) == 3
    assert conn.execute("SELECT count(*) FROM opportunity WHERE state='REJECTED'").fetchone()[0] == 3
    assert conn.execute("SELECT count(*) FROM gate_result WHERE opportunity_id=%s", (ids[0],)).fetchone()[0] == 7
    stored = conn.execute(
        "SELECT value FROM assumption WHERE opportunity_id=%s AND scenario='BASE' AND name='return_rate'", (ids[0],)
    ).fetchone()[0]
    assert stored == D("0.05")
    _, again = db.save(conn, e)
    hashes = conn.execute(
        "SELECT DISTINCT inputs_sha256 FROM calc_run WHERE opportunity_id = ANY(%s)", ([ids[0], again[0]],)
    ).fetchall()
    assert len(hashes) == 1  # same inputs, same hash


def test_failed_save_leaves_nothing_behind(conn, shop):
    from dataclasses import replace

    base = dict(shop.scenarios["base"])
    base["cac"] = replace(base["cac"], basis="evidence", claim="not-a-claim")
    broken = replace(shop, scenarios=shop.scenarios | {"base": base})
    with pytest.raises(ValueError, match="not a claim ID"):
        db.save(conn, evaluate(broken))
    assert conn.execute("SELECT count(*) FROM research_run").fetchone()[0] == 0


def test_evidence_summary_is_read_from_the_store(s):
    s.verified_critical()
    s.claim("CRITICAL", "COMPLAINT")
    e = db.evidence_for(s.c, s.opp)
    assert sorted(e.critical_statuses) == ["UNVERIFIED", "VERIFIED"]
    assert e.verified_signals == ("MARKET_TRANSACTION",)


def test_command_line_creates_tables_and_saves(db_url, monkeypatch, capsys):
    from pathlib import Path

    from dvi.cli import main

    with psycopg.connect(db_url) as c:
        c.execute("DROP SCHEMA public CASCADE")
        c.execute("CREATE SCHEMA public")
    monkeypatch.setenv("DATABASE_URL", db_url)
    assert main(["init-db"]) == 0
    assert main(["init-db"]) == 1  # a second attempt fails cleanly and keeps the tables
    idea = Path(__file__).parents[1] / "examples" / "online-shop.toml"
    assert main(["evaluate", str(idea), "--save"]) == 0
    assert "Saved as run" in capsys.readouterr().out
    with psycopg.connect(db_url) as c:
        assert c.execute("SELECT count(*) FROM calc_run").fetchone()[0] == 3
