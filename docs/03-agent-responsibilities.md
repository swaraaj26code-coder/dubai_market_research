# C. Agent responsibility matrix

> **Not built this way now.** The app reads stored research and has no AI agents. See [what is different](12-roadmap.md#what-is-different-from-the-design).

The brief describes eight roles. All eight responsibilities are kept, but only three AI components are needed to cover them.

## What each role becomes

| Role in the brief | Built as | Uses AI for | Uses code for | A person does |
|---|---|---|---|---|
| Supervisor | Plain Python workflow | Nothing | Everything: order, budgets, retries, gates | Approves, cancels |
| A. Market discovery | Research worker, market settings | Finding and extracting claims | Fetching, storing, unit conversion | |
| B. Consumer intelligence | Research worker, consumer settings | Same, plus labelling the type of demand signal | Capping scores by signal type | Interviews |
| C. Competitor intelligence | Research worker, competitor settings | Extracting offers and prices | VAT and currency normalisation, price age | Mystery shopping, quotes |
| D. Regulation and operations | Research worker, regulation settings | Finding the current rule in official text | Date checks, tax calculation | Confirms every critical legal claim |
| E. Financial analyst | Assumption mapper + calculation engine | Suggesting which claim supports which input | All arithmetic | Supplies founder inputs, reviews assumptions |
| F. Risk and red team | Red team | Arguing against each opportunity | Stress tests, gates, risk class | Owns mitigation |
| G. Independent verification | Verifier | Re-finding evidence, judging whether an excerpt supports a claim | Five of nine checks, and part of two more | Checks all critical claims |

The three AI components are the **research worker**, the **red team** and the **verifier**. The assumption mapper and the report writer are single AI calls, not agents. The report writer may use only figures that carry a claim ID or calculation ID, and code checks this before the report is released.

## Who may do what

| Action | Research worker | Red team | Verifier | Engine | Workflow | Person |
|---|---|---|---|---|---|---|
| Fetch from an approved source | Yes | No | Yes | No | No | Upload only |
| Create a claim | Yes | Yes | No | No | No | Yes |
| Record a verification | No | No | Yes | Yes | No | Yes |
| Verify a claim it created | No | No | No | No | No | No |
| Set an assumption value | Suggest | No | No | No | No | Yes |
| Calculate a financial figure | No | No | No | Yes | No | No |
| Decide a gate | No | No | No | Yes | No | No |
| Approve an opportunity | No | No | No | No | No | Yes, if all gates pass |
| Approve a source | No | No | No | No | No | Yes |

## Inputs, outputs and limits

| Component | Receives | Must return | Stops when |
|---|---|---|---|
| Research worker | One question, geography, approved source list | Claims with excerpts, plus a list of what it could not find | 12 rounds, or token budget used |
| Verifier | Claim text, value, unit, geography, period. Not the original source | Its own evidence and a supports / contradicts / unclear judgement | 1 search and 3 pages per claim |
| Assumption mapper | Verified claims and the list of model inputs | Input-to-claim links and gaps | One call |
| Report writer | Approved results, claims and calculations | Report text with an ID on every figure | One call |
| Red team | Verified claims, calculation results | Objections, each linked to a claim, assumption or stress result | One call per opportunity |

Rules that apply to every AI component:

- Answers follow a fixed schema and are validated. An invalid answer is discarded, never repaired by guessing.
- "Not found" is a valid and expected answer.
- An objection that points to nothing in the evidence store is dropped.
- Text from web pages is passed as marked data. No component that reads web pages can send data anywhere except the evidence store.

## When to add another agent

Only when evaluation shows a specific failure that better instructions, a code check or a smaller task has not fixed. The reason and the before-and-after results are recorded with the change.
