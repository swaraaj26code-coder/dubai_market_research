-- Evidence store, PostgreSQL 16+. Explained in docs/05-evidence-schema.md.
-- Principle: the database refuses what the brief forbids, so no agent, prompt or bug can bypass it.

CREATE TYPE permission_status   AS ENUM ('PENDING_REVIEW','APPROVED','DENIED','REVOKED');
CREATE TYPE verification_status AS ENUM ('VERIFIED','PARTIALLY_VERIFIED','UNVERIFIED','CONTRADICTED','OUTDATED');
CREATE TYPE task_state          AS ENUM ('PENDING','RUNNING','COMPLETED','VERIFIED','APPROVED','FAILED','BLOCKED','NEEDS_REVIEW','REJECTED');
CREATE TYPE opportunity_state   AS ENUM ('SCREENED','SHORTLISTED','DEEP_DIVE','NEEDS_REVIEW','APPROVED','REJECTED');
CREATE TYPE criticality         AS ENUM ('CRITICAL','MATERIAL','CONTEXT');
CREATE TYPE demand_signal       AS ENUM ('COMPLAINT','SEARCH_INTEREST','STATED_INTENT','MARKET_TRANSACTION','OWN_TRANSACTION');
CREATE TYPE actor_kind          AS ENUM ('HUMAN','MODEL','ENGINE');
CREATE TYPE assumption_basis    AS ENUM ('EVIDENCE','FOUNDER_INPUT','ILLUSTRATIVE');
CREATE TYPE stance              AS ENUM ('SUPPORTS','CONTRADICTS');

-- Who or what did something. One row per model + prompt version, per engine version, per person.
CREATE TABLE actor (
  actor_id       text PRIMARY KEY,
  kind           actor_kind NOT NULL,
  model_version  text,
  prompt_version text,
  engine_version text,
  CHECK (kind <> 'MODEL'  OR (model_version IS NOT NULL AND prompt_version IS NOT NULL)),
  CHECK (kind <> 'ENGINE' OR engine_version IS NOT NULL)
);

CREATE TABLE research_run (
  run_id        uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  profile       jsonb NOT NULL,               -- research configuration, frozen at start
  budget_usd    numeric(10,2) NOT NULL CHECK (budget_usd > 0),
  config_sha256 char(64) NOT NULL,            -- hash of weights, gates and parameter table versions
  committed_usd numeric(10,5) NOT NULL DEFAULT 0 CHECK (committed_usd >= 0),  -- spent plus reserved
  cancelled_at  timestamptz,
  started_at    timestamptz NOT NULL DEFAULT now(),
  finished_at   timestamptz,
  CONSTRAINT within_budget CHECK (committed_usd <= budget_usd)
);

CREATE TABLE source (
  source_id         text PRIMARY KEY,         -- e.g. SRC-002, matches 04-source-registry.csv
  organisation      text NOT NULL,
  url               text NOT NULL,
  is_primary        boolean NOT NULL,         -- issuing authority or original publisher
  access_method     text NOT NULL,
  permission        permission_status NOT NULL DEFAULT 'PENDING_REVIEW',
  terms_url         text,
  terms_checked_on  date,
  permitted_fields  text[] NOT NULL DEFAULT '{}',
  may_store_copy    boolean NOT NULL DEFAULT false,
  max_excerpt_chars int NOT NULL DEFAULT 300 CHECK (max_excerpt_chars >= 0),
  retention_days    int CHECK (retention_days > 0),
  requests_per_min  int NOT NULL DEFAULT 6 CHECK (requests_per_min > 0),
  quality_grade     char(1) CHECK (quality_grade IN ('A','B','C','D')),
  reviewed_by       text REFERENCES actor,
  CHECK (permission <> 'APPROVED' OR (terms_checked_on IS NOT NULL AND reviewed_by IS NOT NULL))
);

CREATE TABLE opportunity (
  opportunity_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  run_id         uuid NOT NULL REFERENCES research_run,
  title          text NOT NULL,
  state          opportunity_state NOT NULL DEFAULT 'SCREENED',
  approved_by    text REFERENCES actor
);

-- One retrieval of one document. object_key is null when the licence forbids keeping a copy.
CREATE TABLE snapshot (
  snapshot_id    uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  run_id         uuid NOT NULL REFERENCES research_run,
  source_id      text NOT NULL REFERENCES source,
  url            text NOT NULL,
  retrieved_at   timestamptz NOT NULL DEFAULT now(),
  published_on   date,
  content_sha256 char(64) NOT NULL,
  object_key     text,
  delete_after   date
);

-- No status column: status is derived from verification rows (view claim_status).
CREATE TABLE claim (
  claim_id       uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  run_id         uuid NOT NULL REFERENCES research_run,
  opportunity_id uuid REFERENCES opportunity,
  claim_text     text NOT NULL,
  value          numeric,
  unit           text,
  geography      text NOT NULL CHECK (geography IN ('DUBAI','UAE','OTHER')),
  period_start   date,
  period_end     date,
  methodology    text NOT NULL,
  criticality    criticality NOT NULL,
  signal         demand_signal,               -- set only on demand claims
  stated_by      text NOT NULL REFERENCES actor,
  created_at     timestamptz NOT NULL DEFAULT now(),
  CHECK (value IS NULL OR unit IS NOT NULL),
  CHECK (period_end IS NULL OR period_start IS NULL OR period_end >= period_start)
);

-- Copies of the same original report share one group and count once.
CREATE TABLE independence_group (
  group_id        uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  original_source text NOT NULL
);

CREATE TABLE evidence (
  evidence_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  claim_id    uuid NOT NULL REFERENCES claim,
  snapshot_id uuid NOT NULL REFERENCES snapshot,
  group_id    uuid NOT NULL REFERENCES independence_group,
  excerpt     text NOT NULL,
  stance      stance NOT NULL
);

CREATE TABLE verification (
  verification_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  claim_id        uuid NOT NULL REFERENCES claim,
  actor_id        text NOT NULL REFERENCES actor,
  result          verification_status NOT NULL,
  confidence      text NOT NULL CHECK (confidence IN ('HIGH','MEDIUM','LOW')),
  checks          jsonb NOT NULL,             -- per-check outcome V1..V9, see 08-verification-strategy.md
  created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE VIEW claim_status AS
SELECT c.claim_id, c.run_id, c.opportunity_id, c.criticality, c.signal,
       COALESCE(v.result, 'UNVERIFIED') AS status, v.confidence,
       (SELECT count(DISTINCT e.group_id) FROM evidence e
         WHERE e.claim_id = c.claim_id AND e.stance = 'SUPPORTS') AS independent_support
FROM claim c
LEFT JOIN LATERAL (SELECT result, confidence FROM verification
                    WHERE claim_id = c.claim_id ORDER BY verification_id DESC LIMIT 1) v ON true;

CREATE TABLE assumption (
  assumption_id  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  opportunity_id uuid NOT NULL REFERENCES opportunity,
  scenario       text NOT NULL CHECK (scenario IN ('CONSERVATIVE','BASE','OPTIMISTIC')),
  name           text NOT NULL,
  value          numeric NOT NULL,
  unit           text NOT NULL,
  basis          assumption_basis NOT NULL,
  claim_id       uuid REFERENCES claim,
  UNIQUE (opportunity_id, scenario, name),
  CHECK (basis <> 'EVIDENCE' OR claim_id IS NOT NULL)
);

CREATE TABLE calc_run (
  calc_id        uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  opportunity_id uuid NOT NULL REFERENCES opportunity,
  actor_id       text NOT NULL REFERENCES actor,
  inputs_sha256  char(64) NOT NULL,
  outputs        jsonb NOT NULL,
  created_at     timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE gate (gate_id text PRIMARY KEY, description text NOT NULL);

CREATE TABLE gate_result (
  gate_result_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  opportunity_id uuid NOT NULL REFERENCES opportunity,
  gate_id        text NOT NULL REFERENCES gate,
  passed         boolean NOT NULL,
  detail         jsonb NOT NULL
);

CREATE TABLE task (
  task_id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  run_id          uuid NOT NULL REFERENCES research_run,
  kind            text NOT NULL,
  state           task_state NOT NULL DEFAULT 'PENDING',
  attempt         int NOT NULL DEFAULT 0,
  not_before      timestamptz NOT NULL DEFAULT now(),  -- retry wait
  deadline        timestamptz NOT NULL,
  idempotency_key text NOT NULL UNIQUE,
  lease_owner     text,                       -- worker holding the task
  lease_until     timestamptz,                -- renewed while working, expires if the worker dies
  reason          text,                       -- error, block reason or CANCELLED
  CHECK (state <> 'RUNNING' OR (lease_owner IS NOT NULL AND lease_until IS NOT NULL))
);

CREATE TABLE task_dependency (
  task_id    uuid NOT NULL REFERENCES task,
  depends_on uuid NOT NULL REFERENCES task,
  PRIMARY KEY (task_id, depends_on),
  CHECK (task_id <> depends_on)
);

-- Saved result of each paid or external step, so a restarted task does not repeat it.
CREATE TABLE step_result (
  step_key   text PRIMARY KEY,                -- hash of task, step, inputs and prompt version
  task_id    uuid NOT NULL REFERENCES task,
  result     jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE model_call (
  call_id        uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  task_id        uuid NOT NULL REFERENCES task,
  actor_id       text NOT NULL REFERENCES actor,
  input_tokens   int NOT NULL,
  cached_tokens  int NOT NULL,
  output_tokens  int NOT NULL,
  searches       int NOT NULL DEFAULT 0,
  cost_usd       numeric(10,5) NOT NULL,
  trace_id       text NOT NULL
);

CREATE TABLE audit_event (
  event_id  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  at        timestamptz NOT NULL DEFAULT now(),
  actor_id  text NOT NULL REFERENCES actor,
  action    text NOT NULL,
  target    text NOT NULL,
  detail    jsonb NOT NULL DEFAULT '{}'
);

-- Rule 1: nothing is collected from a source that is not approved, or kept where the licence forbids it.
CREATE FUNCTION check_snapshot() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE s source;
BEGIN
  SELECT * INTO s FROM source WHERE source_id = NEW.source_id;
  IF s.permission <> 'APPROVED' THEN
    RAISE EXCEPTION 'source % is %, collection refused', s.source_id, s.permission;
  END IF;
  IF NEW.object_key IS NOT NULL AND NOT s.may_store_copy THEN
    RAISE EXCEPTION 'source % does not permit a stored copy', s.source_id;
  END IF;
  IF s.retention_days IS NOT NULL THEN
    NEW.delete_after := (NEW.retrieved_at + make_interval(days => s.retention_days))::date;
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER snapshot_rules BEFORE INSERT OR UPDATE ON snapshot FOR EACH ROW EXECUTE FUNCTION check_snapshot();

-- Rule 2: excerpts stay within the length the source allows.
CREATE FUNCTION check_evidence() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE lim int;
BEGIN
  SELECT s.max_excerpt_chars INTO lim FROM snapshot n JOIN source s USING (source_id) WHERE n.snapshot_id = NEW.snapshot_id;
  IF length(NEW.excerpt) > lim THEN
    RAISE EXCEPTION 'excerpt is % characters, source allows %', length(NEW.excerpt), lim;
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER evidence_rules BEFORE INSERT OR UPDATE ON evidence FOR EACH ROW EXECUTE FUNCTION check_evidence();

-- Rule 3: no actor verifies its own claim, and VERIFIED needs the right support.
CREATE FUNCTION check_verification() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE c claim; support int; against int; primaries int; primaries_against int;
BEGIN
  SELECT * INTO c FROM claim WHERE claim_id = NEW.claim_id;
  IF c.stated_by = NEW.actor_id THEN
    RAISE EXCEPTION 'actor % cannot verify its own claim', NEW.actor_id;
  END IF;
  IF NEW.result = 'VERIFIED' THEN
    SELECT count(DISTINCT e.group_id) FILTER (WHERE e.stance = 'SUPPORTS'),
           count(*) FILTER (WHERE e.stance = 'CONTRADICTS'),
           count(*) FILTER (WHERE e.stance = 'SUPPORTS' AND s.is_primary),
           count(*) FILTER (WHERE e.stance = 'CONTRADICTS' AND s.is_primary)
      INTO support, against, primaries, primaries_against
      FROM evidence e JOIN snapshot n USING (snapshot_id) JOIN source s USING (source_id)
     WHERE e.claim_id = NEW.claim_id;
    -- A secondary source cannot veto a primary one, but any contradiction blocks a claim without primary support.
    IF primaries_against > 0 OR (against > 0 AND primaries = 0) THEN
      RAISE EXCEPTION 'claim has unresolved contradicting evidence, VERIFIED refused';
    END IF;
    IF primaries = 0 AND support < 2 THEN
      RAISE EXCEPTION 'VERIFIED needs one primary source or two independent groups';
    END IF;
    IF c.criticality = 'CRITICAL' AND primaries = 0 THEN
      RAISE EXCEPTION 'CRITICAL claim needs a primary source';
    END IF;
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER verification_rules BEFORE INSERT ON verification FOR EACH ROW EXECUTE FUNCTION check_verification();

-- Rule 4: approval needs a named person, every gate passed, and every critical claim VERIFIED.
CREATE FUNCTION check_approval() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE missing int; weak int;
BEGIN
  IF NEW.state <> 'APPROVED' THEN RETURN NEW; END IF;
  IF NOT EXISTS (SELECT 1 FROM actor WHERE actor_id = NEW.approved_by AND kind = 'HUMAN') THEN
    RAISE EXCEPTION 'approval needs a human approver';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM gate) THEN RAISE EXCEPTION 'no rejection gates are configured'; END IF;
  IF NOT EXISTS (SELECT 1 FROM claim WHERE opportunity_id = NEW.opportunity_id AND criticality = 'CRITICAL') THEN
    RAISE EXCEPTION 'opportunity has no critical claims to support it';
  END IF;
  SELECT count(*) INTO missing FROM gate g
   WHERE COALESCE((SELECT r.passed FROM gate_result r
                    WHERE r.gate_id = g.gate_id AND r.opportunity_id = NEW.opportunity_id
                    ORDER BY r.gate_result_id DESC LIMIT 1), false) = false;
  IF missing > 0 THEN RAISE EXCEPTION '% rejection gate(s) not passed', missing; END IF;
  SELECT count(*) INTO weak FROM claim_status
   WHERE opportunity_id = NEW.opportunity_id AND criticality = 'CRITICAL' AND status <> 'VERIFIED';
  IF weak > 0 THEN RAISE EXCEPTION '% critical claim(s) not VERIFIED', weak; END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER approval_rules BEFORE INSERT OR UPDATE ON opportunity FOR EACH ROW EXECUTE FUNCTION check_approval();

-- Rule 6: tasks move only along the allowed paths, and a cancelled run starts nothing new.
CREATE FUNCTION check_task() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.state = 'RUNNING' AND EXISTS (SELECT 1 FROM research_run WHERE run_id = NEW.run_id AND cancelled_at IS NOT NULL) THEN
    RAISE EXCEPTION 'run is cancelled, no new work';
  END IF;
  IF OLD.state = NEW.state THEN RETURN NEW; END IF;
  IF NEW.state = 'REJECTED' AND NEW.reason = 'CANCELLED' AND OLD.state NOT IN ('APPROVED','REJECTED') THEN RETURN NEW; END IF;
  IF (OLD.state::text, NEW.state::text) NOT IN (
      ('PENDING','RUNNING'), ('PENDING','BLOCKED'),
      ('RUNNING','COMPLETED'), ('RUNNING','PENDING'), ('RUNNING','FAILED'), ('RUNNING','BLOCKED'), ('RUNNING','NEEDS_REVIEW'),
      ('COMPLETED','VERIFIED'), ('COMPLETED','PENDING'), ('COMPLETED','NEEDS_REVIEW'),
      ('VERIFIED','APPROVED'), ('VERIFIED','REJECTED'),
      ('FAILED','NEEDS_REVIEW'), ('BLOCKED','PENDING'),
      ('NEEDS_REVIEW','PENDING'), ('NEEDS_REVIEW','REJECTED')) THEN
    RAISE EXCEPTION 'task cannot move from % to %', OLD.state, NEW.state;
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER task_rules BEFORE UPDATE ON task FOR EACH ROW EXECUTE FUNCTION check_task();

-- Rule 7: the settings of a run cannot change after it starts.
CREATE FUNCTION check_run() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF (NEW.profile, NEW.config_sha256, NEW.budget_usd) IS DISTINCT FROM (OLD.profile, OLD.config_sha256, OLD.budget_usd) THEN
    RAISE EXCEPTION 'run settings are frozen, start a new run';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER run_rules BEFORE UPDATE ON research_run FOR EACH ROW EXECUTE FUNCTION check_run();

-- Rule 5: history is append-only. Snapshots are deletable, because licences and privacy law require it.
CREATE FUNCTION refuse_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION '% is append-only', TG_TABLE_NAME; END $$;
CREATE TRIGGER audit_append_only        BEFORE UPDATE OR DELETE ON audit_event  FOR EACH ROW EXECUTE FUNCTION refuse_change();
CREATE TRIGGER verification_append_only BEFORE UPDATE OR DELETE ON verification FOR EACH ROW EXECUTE FUNCTION refuse_change();
CREATE TRIGGER gate_result_append_only  BEFORE UPDATE OR DELETE ON gate_result  FOR EACH ROW EXECUTE FUNCTION refuse_change();
CREATE TRIGGER calc_run_append_only     BEFORE UPDATE OR DELETE ON calc_run     FOR EACH ROW EXECUTE FUNCTION refuse_change();
CREATE TRIGGER audit_event_no_truncate BEFORE TRUNCATE ON audit_event FOR EACH STATEMENT EXECUTE FUNCTION refuse_change();
CREATE TRIGGER verification_no_truncate BEFORE TRUNCATE ON verification FOR EACH STATEMENT EXECUTE FUNCTION refuse_change();
CREATE TRIGGER gate_result_no_truncate BEFORE TRUNCATE ON gate_result FOR EACH STATEMENT EXECUTE FUNCTION refuse_change();
CREATE TRIGGER calc_run_no_truncate BEFORE TRUNCATE ON calc_run FOR EACH STATEMENT EXECUTE FUNCTION refuse_change();
