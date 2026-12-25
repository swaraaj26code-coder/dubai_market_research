# A. Product requirements

## Purpose

Help a founder decide which business to start in Dubai, and which to avoid, using evidence that can be checked and numbers that can be recalculated.

A good result may be "none of these". The system succeeds when its answer is right and traceable, not when it produces a recommendation.

## Users

| User | Needs |
|---|---|
| Founder | A ranked shortlist, the reasons, the risks, and what to test next |
| Reviewer | To check any claim against its source in under a minute |
| Source approver | To decide which sources may be used, on what terms |
| Administrator | Budgets, access, retention, versions |

One person may hold several of these roles, except that nobody can approve their own claims (see [evidence schema](05-evidence-schema.md)).

## Research profile

Every run starts from a saved profile. Fields: geography, customer type (B2B, B2C), sectors included and excluded, business models, capital in AED, founder residency and visa status, operating model (remote, local, hybrid), horizon (1, 3 or 5 years), risk appetite, target return, hours available.

A missing field is never guessed. The run either stops and asks, or produces separate results for labelled scenarios. Every page of the report shows which profile values were supplied and which were illustrative.

## Functional requirements

Stage refers to the [roadmap](12-roadmap.md). S3 is the first working version (MVP).

| ID | Requirement | Accepted when | Stage |
|---|---|---|---|
| FR-01 | Store a research profile and freeze it for the run | Changing the profile mid-run has no effect on that run | S1 |
| FR-02 | Refuse collection from any source not approved in the registry | Case RS-01 passes | S2 |
| FR-03 | Record source, URL, publication date, retrieval time and content hash for every page used | Any figure in the report leads to its snapshot | S2 |
| FR-04 | Store each material statement as a claim with its value, unit, geography, period and method | No figure appears in a report without a claim ID or calculation ID | S2 |
| FR-05 | Keep Dubai and UAE-wide findings separate | Case CS-02 passes | S2 |
| FR-06 | Verify claims independently of the agent that made them | The database refuses self-verification | S2 |
| FR-07 | Count copies of one original report as one source | Case CS-04 passes | S2 |
| FR-08 | Separate complaints, search interest, stated intent and paid transactions | Cases FD-01 to FD-05 pass | S2 |
| FR-09 | Do all arithmetic in the Python engine | All reference calculations match to AED 0.01 | S1 |
| FR-10 | Produce conservative, base and optimistic scenarios over 12, 36 and 60 months | Every input shows whether it is evidence, founder input or illustrative | S1 |
| FR-11 | Apply UAE tax rules by date | Case FA-03 passes | S1 |
| FR-12 | Run seven stress tests and produce a risk register | Results match the reference table in the [calculation specification](07-calculation-spec.md) | S1 |
| FR-13 | Report attractiveness, risk and evidence confidence as three separate results | No combined score exists anywhere | S1 |
| FR-14 | Apply seven rejection gates before ranking | An opportunity that fails a gate cannot be approved, even by an administrator | S1 |
| FR-15 | Show how the ranking changes when weights change | Case RK-01 passes | S1 |
| FR-16 | Run as a resumable workflow with budgets, deadlines and cancellation | Cases WC-01 to WC-03 pass | S3 |
| FR-17 | Require a named person to approve an opportunity | The database refuses approval by a model | S3 |
| FR-18 | Produce the report with links, formulas and limitations | Every recommendation states why it is attractive, the evidence, what would invalidate it, and the next test | S3 |
| FR-19 | Screen 15 to 20 sectors and deep-dive up to five opportunities | Returns fewer when evidence is thin (case GT-04) | S4 |
| FR-20 | Track customer experiments and feed results back as evidence | An experiment result can raise or lower a score with a full trail | S5 |

## Quality requirements

| ID | Requirement |
|---|---|
| NFR-01 | Any approved result can be recalculated from stored inputs and gives the same numbers |
| NFR-02 | A crashed worker loses at most one AI call of work and repeats no paid step that was already saved |
| NFR-03 | A run stops at its budget. It does not warn and continue |
| NFR-04 | Every AI call records model, prompt version, tokens and cost |
| NFR-05 | Content from the web is treated as data and can never change instructions, scores or statuses |
| NFR-06 | Personal data is not collected. Anything collected by accident is removed before storage |

## The first version (MVP)

Scope: screen three sectors lightly, then take two opportunities through the full process. One should be promising. The other is chosen by the reviewer before the run as one they expect to fail, and its expected verdict is kept sealed.

The MVP passes when all six are true:

1. One opportunity reaches deep research with every critical claim verified against a primary source.
2. A person checks all critical claims and 30 other claims without seeing the system's verdict, and at least 95% are supported by the cited page.
3. The weak opportunity is rejected at a named gate, for a reason the reviewer accepts when the seal is opened.
4. All reference calculations match to AED 0.01.
5. A planted false statistic is caught and a planted instruction in a web page is ignored.
6. The worker is stopped mid-run, and the run finishes with no duplicate cost.

Out of scope for the MVP: paid data, social platforms, Monte Carlo analysis, a web interface beyond the report and a review list, multiple customers, and live customer experiments.

## What the platform cannot do

- It cannot prove demand from desk research alone. The strongest desk evidence is that people already pay competitors. Only a real test shows that they will pay you.
- It cannot give legal or tax advice. It records what official sources say and flags what an adviser must confirm.
- It cannot predict failure probabilities. No defensible data source for that was found, so it reports break points instead.
