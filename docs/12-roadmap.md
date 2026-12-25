# L. Staged implementation roadmap

Each stage ends with a test, not a date. The next stage starts only when the test passes.

**Now:** S1 and a simpler S2 are built and their tests pass. The research part of S4 was done once by Claude Code: 18 sectors, 112 ideas and 16 full dossiers. Next is your part: confirm the critical claims, give your capital, and run the first test with real customers.

## What is different from the design

You chose this on 25 December 2026: a simple app for Vercel, no API key, and research stored in advance. The research directive of the same day added the wide search, the scores in percent and the [research report](14-research-report.md).

| Design | Now |
|---|---|
| AI agents research while the app runs | Claude Code did the research once. The results are in [dvi/data](../dvi/data) |
| PostgreSQL | Files loaded into memory. The database work is kept in [later/postgres](../later/postgres) |
| A separate AI verifier | Code checks each quote, number, source, date and gate. A person must confirm critical claims. No second AI checked the meaning |
| Attractiveness score and ranking | A [score](07-calculation-spec.md#discovery-score) from Claude's ratings on your eight criteria. Missing evidence and a failed forecast limit it. The ratings are judgements |
| Workflow with budgets and retries | Not needed, because nothing runs in the background |
| Red team and approval step | No separate agent and no approval step. Every idea says why it may fail, and the stress tests and gates are built |
| Sign-in and roles | None. Your checks stay in your browser |

## Stages

| Stage | Builds | Finished when | Needs from you |
|---|---|---|---|
| S0 Review | Nothing | Decisions in the [README](../README.md) made, first sources approved | Decisions, registry sign-off |
| S1 Calculation core | Database, calculation engine, tax rules, stress tests, gates, scoring. No AI | All eight reference cases match and all database rules hold on a real PostgreSQL server | Review of formulas and score end points |
| S2 Evidence | Stored claims with quotes, source checks, 16 dossiers, investor dashboard with PDF memo and Excel model | Tests pass and every stored quote is found on its page. **Done** | Confirm critical claims, decide on sources |
| S3 MVP | Workflow, red team, approval step, report | The six MVP conditions in the [requirements](01-prd.md) are met | A sealed second opportunity, claim checking |
| **Go or no-go** | | | **Your decision** |
| S4 Full funnel | 15 to 20 sectors, five deep dives, full evaluation. **Done once by Claude Code, outside the app:** 18 sectors, 16 dossiers. The automatic version is not built | Three full runs meet the release thresholds | Checking time, any paid data |
| S5 Real-world validation | Experiment tracking, results fed back as evidence | At least one opportunity has a verified result from real customers | A person to run tests, permits, budget |
| S6 Production | Sign-in and roles, cloud deployment, backups, monitoring, security review | Thresholds hold on two releases in a row and a restore test passes | Hosting and access decisions |

S1 has no AI and is useful by itself: you could enter your own numbers for any business idea and get the full stress test and rejection gates.

## What sets the calendar

Not the coding. If Claude Code builds S1 to S3, writing the code and tests should take one to two hours of machine time, based on roughly 130,000 tokens of output plus test runs and fixes. The waiting is elsewhere:

- replies on data licences (Data.Dubai, the statistics centre, the Department of Economy and Tourism),
- your review at each stage,
- permits for surveys or online sales before S5.

Start the licence requests during S0, since they do not depend on any code.

## Go or no-go after S3

| Go on if | Stop or change if |
|---|---|
| All six MVP conditions pass | A critical claim turned out wrong after being marked verified |
| Official sources cover most critical claims | More than half of critical claims have no usable source |
| You expect to repeat this research, or to sell it | You only need one decision. Use S1 and the templates by hand instead |
| Actual cost is within twice the estimate | Cost is higher and no cheaper method keeps the quality |

## S5: testing with real customers

Ordered from weakest to strongest evidence. Each needs its own permit check.

| Test | Shows | Check first |
|---|---|---|
| 10 to 15 problem interviews | Whether the problem is real and how it is solved today | Whether the Dubai survey rules cover it, and consent |
| Three written supplier quotes | Real costs | Nothing special |
| Landing page with adverts | Interest at a measured cost per lead | Advertiser permit, business licence |
| Signed letters of intent (B2B) | Serious intention | Wording by an adviser |
| Paid pilot or pre-order | Willingness to pay | A licence covering the activity, or a licensed partner |

For each test, the pass and fail levels are written down before it starts. Example: "Stop if the cost per paying customer is above AED X, where X is the CAC at which break-even volume equals reachable volume." The engine calculates X.

## Main project risks

| Risk | Early sign | Response |
|---|---|---|
| Key official data cannot be licensed | No answer or a refusal during S0 | Use first-party quotes and interviews, narrow the sectors |
| The verifier misses errors the researcher makes | Human sample below 95% | Add a second AI vendor for verification |
| Reviewers become the bottleneck | Tasks waiting more than three days | Fewer opportunities per run, not lighter checks |
| Tax or licence rules change | Terms or rule check fails on a run | Parameter table is dated. Update it and recalculate |
| The platform grows beyond its use | Work on S4 to S6 before the S3 decision | Hold the go or no-go meeting |

## What S1 delivered

1. Project layout, tests and a [GitHub check](../.github/workflows/checks.yml) that runs on every push.
2. The [database rules](../later/postgres/schema.sql) as tests on a real PostgreSQL server, including workers competing for the same task.
3. The engine, matching all eight reference cases.
4. The dated [UAE parameter table](../dvi/uae_params.toml).
5. Seven gates, scoring and the 18-variation stability test.

Points to review are listed under "Choices made while building S1" in the [calculation specification](07-calculation-spec.md).
