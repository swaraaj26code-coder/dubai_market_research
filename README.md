# Dubai Venture Intelligence

A web app that helps a founder choose a business to test in Dubai. It ranks 112 ideas from 18 sectors and works out 16 of them in full: how much each one needs, what it could earn and what it could lose. Every figure opens to show its formula, inputs and sources. It works on a phone, in dirhams or rupees.

The research is already done and stored in files. The app only reads those files and recalculates, so it needs no AI service, no API key and no database.

**Status, 25 December 2026:** nothing here is ready for full investment. Nine ideas are worth a small test, and e-invoicing help for small companies comes first with 62 out of 100. No customer was asked, no person has confirmed a critical claim yet, and 474 of 524 forecast inputs are assumptions. The [research report](docs/14-research-report.md) has the results.

## Run it

Needs Python 3.12. In PowerShell, from this folder:

```powershell
python -m venv .venv
.venv\Scripts\pip install -e ".[dev]"
.venv\Scripts\uvicorn app:app --reload
```

Then open http://127.0.0.1:8000.

| Page | What it is for |
|---|---|
| Overview | The whole range, the four strongest ideas, risk against return, and how far to trust it. Enter your own capital here |
| Dossiers | The 16 ideas worked out in full: decision memo, market, financials with sliders, and risks. Save the memo as PDF or the model as Excel |
| Compare | Two to six ideas side by side, and what happens if you split your money |
| Discover | All 112 ideas with their score. Search, and filter by sector, class or country of the model |
| Findings | Competitor prices, customer problems, market size, costs, gaps, and tests to run with customers |
| Evidence | Each claim with its quote and link. You confirm or reject it. A second tab lists the sources |

**AED or rupees:** use the switch at the top of any page. One dirham counts as 26 rupees. This is a fixed rate, not the market rate. To change it, edit `INR_PER_AED` in [stored.py](dvi/stored.py).

Your checks and capital are saved only in your browser. The app sends them to its own server to calculate and does not store them there.

The recommendation comes from [fixed rules](docs/07-calculation-spec.md#returns-and-the-recommendation), not from an AI. The [scores](docs/07-calculation-spec.md#discovery-score) start from Claude's ratings, which are limited by evidence and forecasts. The written judgement in each memo is Claude's too, and is marked that way.

## Put it on Vercel

1. Sign in at [vercel.com/new](https://vercel.com/new) with the GitHub account that owns this repository.
2. Choose the repository and press Deploy. Keep the default settings. There are no environment variables to set.

After that, every push to `main` updates the site. The app has no sign-in, so anyone with the address can read it. The live site is https://dubai-venture-intelligence.vercel.app, tested on 25 December 2026.

## Add or update research

| To do | How |
|---|---|
| Add an idea to the list | Add it to [opportunities.json](dvi/data/opportunities.json), with a rating from 0 to 100 for each criterion |
| Work out an idea in full | Copy a file in [dvi/data/scenarios](dvi/data/scenarios), change the numbers, and add an entry with the same name to [memos.json](dvi/data/memos.json). Then run `python tools/simulate.py` |
| Change the numbers of a dossier | Edit its file in [dvi/data/scenarios](dvi/data/scenarios), then run `python tools/simulate.py` |
| Add a claim | Add it to [claims.json](dvi/data/claims.json) with an exact quote and link. Its source must be marked `APPROVE` in [sources.csv](dvi/data/sources.csv) |
| Change prices, problems or gaps | Edit [findings.json](dvi/data/findings.json) |
| Check that every quote is still on its page | `python tools/collect.py recheck` |
| Run the tests | `pytest` |

The app refuses an input marked `evidence` if its number differs from its claim without a note. Laws and prices count as out of date after 30 days and fees after 90 days, so expect to repeat the check.

## Documents

Start with the [research report](docs/14-research-report.md). The others describe the full platform in the original brief. The app is a simpler version of it: [what is different](docs/12-roadmap.md#what-is-different-from-the-design).

| Item | Document | What it settles |
|---|---|---|
| A | [Product requirements](docs/01-prd.md) | What the system must do, and how we know the first version works |
| B | [Architecture review](docs/02-architecture-review.md) | Fourteen problems in the brief and the decision taken on each |
| C | [Agent responsibilities](docs/03-agent-responsibilities.md) | Which parts are AI, which are ordinary code, which need a person |
| D | [Source strategy](docs/04-source-strategy.md) and [registry](dvi/data/sources.csv) | 99 sources, and which ones may be used |
| E | [Evidence schema](docs/05-evidence-schema.md) and [SQL](later/postgres/schema.sql) | How claims, evidence and approvals are stored, and what the labels mean |
| F | [Supervisor workflow](docs/06-supervisor-workflow.md) | States, retries, budgets, cancellation, human approval |
| G | [Calculation specification](docs/07-calculation-spec.md) | Formulas, UAE tax rules, stress tests, scores, rejection gates |
| H | [Verification strategy](docs/08-verification-strategy.md) | Nine checks that decide a claim's status |
| I | [Security and observability](docs/09-security-observability.md) | Threats, roles, retention, monitoring |
| J | [Evaluation plan](docs/10-evaluation-plan.md) | 59 test cases, of which 32 run today, and the release thresholds |
| K | [Cost estimate](docs/11-cost-estimate.md) | Cost per run and per month of the full platform |
| L | [Roadmap](docs/12-roadmap.md) | Stages, exit tests and stop points |
| M | [Design system](docs/13-design-system.md) | Colours, type, spacing, layout and components |
| N | [Research report](docs/14-research-report.md) | The answer, the shortlist, the ten best ideas and what is still unknown |

## Decisions needed from you

| # | Decision | Default if you have no preference |
|---|---|---|
| 1 | Your capital, where you live, visa status, hours per week, sectors you rule out | Three labelled examples: AED 50,000, 150,000 and 500,000. They are illustrations, not assumptions about you |
| 2 | Is this for choosing your own business, or a product you will sell to others? | Own use. Selling the output needs stricter data licences and proper multi-user access |
| 3 | Who signs off legal and tax claims? | You, with a UAE adviser before you spend money |
| 4 | May the app keep using short quotes from sites whose terms were not found? | Yes, until you decide. The [registry](dvi/data/sources.csv) marks them |

Already decided: no AI calls in the app, no Temporal and no LangGraph, no social media data.

## Facts that still need checking

These could not be confirmed from an official source, and the app treats them as unverified:

- **Licences for each idea.** No activity or approval was confirmed with an authority. For property management, tutoring, compliance services and debt reminders this can decide the case.
- **Mainland licence fees.** Published figures range from about AED 7,000 to AED 38,000 and come from set-up agents, not the Department of Economy and Tourism.
- **Surveys.** The law's text and press reports differ on whether asking your own prospective customers needs a permit.
- **Data.Dubai.** The portal refused an automated visit, so a person needs to register and read its licence.
- **Health insurance and visa costs per employee.**
