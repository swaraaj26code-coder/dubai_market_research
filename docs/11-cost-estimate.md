# K. Infrastructure and operating cost estimate

> **Not built this way now.** The app reads stored research and has no AI or database cost. See [what is different](12-roadmap.md#what-is-different-from-the-design).

**Short answer:** about USD 28 per MVP run and USD 114 per full research run in AI costs. The larger cost is human checking time.

Published prices were read on 25 December 2026. The amount of work per run is a planning assumption that the first real run will replace. AED figures use 3.6725 per US dollar, a rate from general knowledge that was not checked today.

## Prices used

| Item | Price | Source |
|---|---|---|
| Claude Opus 5.6 input / output | USD 4 / 20 per million tokens | [Claude pricing](https://platform.claude.com/docs/en/about-claude/pricing) |
| Prompt cache write / read | USD 5 / 0.20 per million tokens | Same |
| Web search | USD 10 per 1,000 searches | Same |
| Batch processing | 50% off tokens | Same |
| Langfuse Cloud | Free for 50,000 units, or USD 29 a month for 100,000 | [Langfuse pricing](https://langfuse.com/pricing) |
| PostgreSQL, small, AWS UAE region | About USD 55 a month | [Bytebase tracker](https://www.bytebase.com/dbcost/rds/instance/db.t4g.medium/), third party |

## Cost of one step

| Step | Assumed work | USD |
|---|---|---|
| Research task | 12 rounds, 8,000 tokens of fixed instructions, 6,000 read and 1,200 written per round, 4 searches | 0.91 |
| Verify one claim | 12,000 read, 1,500 written, 1 search | 0.09 |
| Map assumptions, per opportunity | 40,000 read, 6,000 written | 0.28 |
| Red team, per opportunity | 60,000 read, 8,000 written | 0.40 |
| Write the report | 150,000 read, 25,000 written | 1.10 |

Without prompt caching, a research task would cost USD 2.61 instead of 0.91.

## Cost of one run

| | MVP run | Full run |
|---|---|---|
| Scope | 3 sectors, 2 opportunities | 18 sectors, 5 opportunities |
| Research tasks | 16 | 76 |
| Claims verified | 60 | 200 |
| Research | 14.60 | 69.36 |
| Verification | 5.28 | 17.60 |
| Assumptions, red team, report | 2.46 | 4.50 |
| Allowance for retries and rework, 25% | 5.59 | 22.87 |
| **Total, USD** | **27.93** | **114.33** |
| **Total, AED** | **about 103** | **about 420** |
| Hard limit set in the workflow, USD | 40 | 200 |

If the work assumption is wrong by a factor of two, a full run costs about USD 229 and would stop at its limit.

## Cost per month

| | MVP phase | Pilot phase |
|---|---|---|
| AI runs | 4 MVP runs | 2 full runs |
| Evaluation passes, about USD 30 each | 4 | 4 |
| AI total | USD 232 (about AED 850) | USD 349 (about AED 1,280) |
| Database | Local, free | USD 55 |
| Monitoring | Free tier | USD 29 |
| Servers and document storage | Local, free | Not priced. Needs a quote |

An A/B comparison costs two evaluation passes, about USD 60.

## Human time

Based on 3 to 5 minutes per claim, which is an assumption.

| | MVP run | Full run |
|---|---|---|
| Critical claims, if one in five | 12 | 40 |
| Sample of other claims | 30 | 30 |
| Checking time | 2 to 3.5 hours | 3.5 to 6 hours |

Reading source terms, legal advice, interviews and experiments come on top.

## Ways to lower the cost

1. Keep instructions fixed so caching works. Already assumed above.
2. Use batch processing for evaluation. Up to 50% off.
3. Reuse verified claims that are still in date across runs.
4. Use a smaller model, Claude Haiku 5.5 at USD 0.10 / 0.50, only for sorting pages. Test quality first.

## Not included

Paid market reports, legal and tax advice, licences and permits, advertising for experiments, staff time, and building the system.
