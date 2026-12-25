# F. Supervisor workflow

> **Not built this way now.** The app reads stored research and has no workflow engine, queue or budget. See [what is different](12-roadmap.md#what-is-different-from-the-design).

The Supervisor is a plain Python program that keeps its state in PostgreSQL. There is no separate workflow engine. It decides order, limits and stops. It never judges evidence and never calls an AI model to decide what happens next.

## One run

```mermaid
flowchart TD
  A[Freeze profile, budget and settings] --> B[Screen sectors]
  B --> C{Any candidate with<br/>real demand evidence?}
  C -- No --> Z[Report: no opportunity found]
  C -- Yes --> D[Deep research per opportunity]
  D --> E[Verify claims]
  E --> F{Critical claims verified?}
  F -- No, first time --> D
  F -- No, second time --> N[Needs review]
  F -- Yes --> G[Calculate and stress test]
  G --> H{All seven gates passed?}
  H -- No --> R[Rejected, with gate and reason]
  H -- Yes --> I[Red team]
  I --> J[Score and test ranking stability]
  J --> K{Person approves?}
  K -- Yes --> L[Report and validation plan]
  K -- No --> R
```

## Task states

These states describe work, not truth. A task that is `VERIFIED` has passed its output checks. Whether a claim is true is recorded separately.

| From | To | When |
|---|---|---|
| PENDING | RUNNING | A slot, the budget and all required inputs are available |
| PENDING | BLOCKED | A required source is not approved |
| RUNNING | COMPLETED | Output saved and matches its schema |
| RUNNING | PENDING | A retry is due, or the worker stopped and its lease expired |
| RUNNING | FAILED | Attempts used up, or the deadline passed |
| RUNNING | NEEDS_REVIEW | The AI declined, or its answer was invalid twice |
| RUNNING | BLOCKED | The source refused access |
| COMPLETED | VERIFIED | Output checks passed |
| COMPLETED | PENDING | Output checks failed once, so the task is redone |
| COMPLETED | NEEDS_REVIEW | Output checks failed twice |
| VERIFIED | APPROVED | A person accepted it. Required only for opportunities and critical claims |
| VERIFIED | REJECTED | A person or a gate refused it |
| FAILED | NEEDS_REVIEW | Always, so failures are never silent |
| BLOCKED | PENDING | The source was approved or an alternative was supplied |
| NEEDS_REVIEW | PENDING | A person added evidence or changed the question |
| NEEDS_REVIEW | REJECTED | A person closed it |
| Any open state | REJECTED | The run was cancelled. The reason is recorded as `CANCELLED` |

The database enforces this table. There is no route from `NEEDS_REVIEW` to `VERIFIED` or `APPROVED`. A person can supply new evidence, which goes through the same checks. A person cannot wave a failed check through.

## How the worker runs

The worker repeats one short loop:

1. Take the next `PENDING` task whose dependencies are finished and whose waiting time has passed. The database locks the row, so two workers cannot take the same task.
2. Mark it `RUNNING` with a two-minute lease, and renew the lease every 30 seconds.
3. Do the work step by step, saving each result as it arrives.
4. Save the output and the new state together, in one database transaction.
5. Put tasks with an expired lease back to `PENDING`. This is how work continues after a crash.

A worker may save its output only while it still holds the lease. If it was frozen and another worker took over, its late result is discarded.

Waiting for a person needs no running program. The task sits in the database until someone decides, and the loop checks for due reminders.

## Limits

All values are settings. These are the starting points.

| Control | Default |
|---|---|
| Parallel research tasks | 4 |
| Parallel requests to one source | 1 |
| Budget per run | USD 40 for the MVP, USD 200 for a full run |
| Budget per research task | 12 rounds and 4 searches |
| Deadline per research task | 15 minutes |
| Deadline per run, excluding human waits | 6 hours |
| Wait for a human decision | 14 days, reminder at 3 and 10 days, then `NEEDS_REVIEW` |
| Rework after failed verification | Once |

The budget is reserved before each AI call using its maximum possible cost, then corrected to the actual cost. The database refuses a reservation that would pass the limit, so a run cannot overshoot.

## Retries

| Problem | Action |
|---|---|
| Network error, timeout, server error | Up to 4 attempts, waiting 5, 10 and 20 seconds, plus a random delay |
| Rate limit | Wait as long as the service asks, up to 10 minutes |
| AI answer does not match the schema | Discard, retry once, then `NEEDS_REVIEW` |
| AI declines the request | No retry. `NEEDS_REVIEW` |
| Login, CAPTCHA, block page | No retry. `BLOCKED` |
| Source not approved, budget used up, invalid input | No retry |

Retries happen in the worker only. The Anthropic SDK retries twice by default, so that is switched off. Otherwise four attempts would become twelve.

## Crash safety

- Each AI call and each fetch is its own saved step. A crash loses at most the call in progress.
- Each step has a key built from the run, the task, the input hash and the prompt version. Before a paid call or a fetch, the step looks for a saved result under that key.
- A restarted task runs from the top and picks up its saved steps, so it continues where it stopped.
- Conversation history and documents are kept in storage. The task holds only references.

One gap remains: if a worker dies after the AI service has answered but before the answer is saved, that single call is paid for twice. The budget reservation covers it.

## Where the code lives

| Workflow code | Step code |
|---|---|
| Order, branching, timers, budgets, waiting for people | AI calls, web requests, calculations, gates, report building |

The two are kept apart so the workflow can be tested without a network or an AI model.

## Resolving conflicts between agents

1. If the disagreement is about scope (Dubai or UAE, year, with or without VAT), the claims are separated and both are kept.
2. If a primary source settles it, that claim stands and the other is marked `CONTRADICTED`.
3. If two primary sources disagree, both are shown and the opportunity becomes `NEEDS_REVIEW`.
4. If only secondary sources exist, the claim is not verified, and the calculation uses the less favourable value, marked as illustrative.

No step asks an AI model to pick a winner.

## Cancelling

A person can cancel at any time. New work stops at once, running AI calls finish or time out, spending is totalled, and everything already collected is kept with its state.
