# E. Evidence data schema

> **Not built this way now.** The app reads stored research and has no database. The same evidence rules are checked in Python, in [check.py](../dvi/check.py). See [what is different](12-roadmap.md#what-is-different-from-the-design).

The full definition is in [schema.sql](../later/postgres/schema.sql) for PostgreSQL 16 or later. This page explains the design.

## Labels in the app

Every figure carries one of these labels. They follow the six groups in the research directive, with "verified" split in two.

| Label | When it is used |
|---|---|
| Verified fact | An original source says it, or two independent ones do. Rules, fees and demand also need a person to confirm them |
| Partly verified | An original source says it, but nobody has confirmed it yet, or a part is missing |
| Third-party estimate | A newspaper or research firm says it. The original was not opened |
| Customer opinion or survey | What people said when asked, or one person's story. Claim type `OPINION` |
| Claude's view | An AI judgement, such as a rating, a need, a gap or a risk |
| Assumption | A number chosen for a forecast, without a source |
| Unverified | Seen in a search result only. It shows that sources disagree and is never used in a calculation |

The other claim types are `LAW`, `FEE`, `PRICE`, `QUOTE`, `STATISTIC`, `MARKET` and `OTHER`. The type decides [how old a source may be](08-verification-strategy.md#how-old-a-source-may-be).

## Main idea

The rules the brief cares about most are enforced by the database. A mistaken prompt, a faulty agent or a bug in the workflow cannot get around them.

| The database refuses | Rule |
|---|---|
| Collecting from a source that is not approved | 1 |
| Keeping a page copy where the licence forbids it | 1 |
| An excerpt longer than the source allows | 2 |
| An actor verifying its own claim | 3 |
| VERIFIED without one primary source or two independent ones | 3 |
| VERIFIED on a critical claim without a primary source | 3 |
| VERIFIED while a primary source contradicts the claim | 3 |
| Approval by anyone other than a person | 4 |
| Approval with a failed, missing or unconfigured gate | 4 |
| Approval with no critical claims, or with one not verified | 4 |
| Editing, deleting or emptying the tables of verifications, gate results, calculations and audit events | 5 |
| Spending above the run budget | Table check |
| A task skipping a step, or starting in a cancelled run | 6 |
| Changing the founder profile, budget or settings of a run after it is created | 7 |
| A number without a unit, or an "evidence" assumption without a claim | Table checks |

**Tested in S1, then set aside:** the rules ran as [tests](../later/postgres/test_database.py) on a real PostgreSQL server. They include attempts to break each group of rules, two open transactions taking different tasks, and six workers sharing 40 tasks with no task taken twice.

## How the tables connect

```mermaid
erDiagram
  RESEARCH_RUN ||--o{ OPPORTUNITY : contains
  RESEARCH_RUN ||--o{ TASK : schedules
  SOURCE ||--o{ SNAPSHOT : "fetched as"
  SNAPSHOT ||--o{ EVIDENCE : "quoted in"
  CLAIM ||--o{ EVIDENCE : "supported or contradicted by"
  INDEPENDENCE_GROUP ||--o{ EVIDENCE : groups
  CLAIM ||--o{ VERIFICATION : "judged by"
  OPPORTUNITY ||--o{ CLAIM : "argued with"
  OPPORTUNITY ||--o{ ASSUMPTION : "modelled with"
  CLAIM |o--o{ ASSUMPTION : justifies
  OPPORTUNITY ||--o{ CALC_RUN : "calculated in"
  OPPORTUNITY ||--o{ GATE_RESULT : "tested by"
  TASK ||--o{ MODEL_CALL : spends
  TASK ||--o{ STEP_RESULT : saves
  TASK ||--o{ TASK_DEPENDENCY : "waits for"
```

## Fields required by the brief

| Brief | Where it is stored |
|---|---|
| Claim text, value, unit, geography, period, methodology | `claim` |
| Source address and organisation | `source`, `snapshot.url` |
| Publication date, retrieval date | `snapshot.published_on`, `snapshot.retrieved_at` |
| Evidence excerpt | `evidence.excerpt` |
| Source independence group | `independence_group` |
| Verification result and confidence | `verification`, read through the view `claim_status` |

## Design choices

- **No status column on a claim.** The status comes from the latest verification record, and is `UNVERIFIED` when there is none. Nobody can set a claim to verified directly.
- **Primary beats secondary.** A wrong blog post cannot block a claim backed by an official text. Without a primary source, any contradiction blocks the claim.
- **Criticality.** `CRITICAL` means the recommendation would change if the claim were wrong. Legal, tax, licence, demand and main cost claims are always critical.
- **Assumptions state their basis.** `EVIDENCE` needs a linked claim. `FOUNDER_INPUT` comes from you. `ILLUSTRATIVE` is shown as such on every page where it is used.
- **Snapshots can be deleted.** Licences and privacy rules require it. The hash, excerpt and link remain, so the claim can still be audited.
- **Versions.** Every AI actor carries its model and prompt version, and every calculation carries its engine version and a hash of its inputs.

## Known limits

- Evidence added after an approval does not undo that approval by itself. A nightly job lists approved opportunities with new contradicting evidence, for a person to review.
- The first claim-to-group assignment depends on correct detection of copied reports, covered in the [verification strategy](08-verification-strategy.md).
- A database administrator can still disable these rules. Admin access is logged and kept separate from daily use.
