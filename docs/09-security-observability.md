# I. Security and observability requirements

> **Not built this way now.** The app reads stored research and has no sign-in, roles or monitoring. See [what is different](12-roadmap.md#what-is-different-from-the-design).

Items marked **MVP** are needed for the first version. The rest are needed before anyone other than you uses the system.

## Main threats

| Threat | Protection | When |
|---|---|---|
| A web page tells the AI to change a result | Page text is passed as marked data. Statuses, scores and gates are set by code. AI components have no tool that can change them | MVP |
| A web page tries to extract information | AI components can only fetch approved sources and write to the evidence store. All other outgoing traffic is blocked | MVP |
| An agent uses a forbidden source | The database refuses it, not just the prompt | MVP |
| Runaway cost | Budget is reserved before each call, with a hard stop per run and a monthly cap set at the AI provider | MVP |
| A leaked key | Keys are held in the environment locally and in a secrets manager in the cloud, never in code, logs or prompts | MVP |
| Harmful file from the web | Files are parsed in a separate process without network access, with size and time limits | MVP |
| Someone changes history | Verification, gate, calculation and audit tables are append-only | MVP |
| Someone sees data they should not | Roles below, checked on the server | Before sharing |
| Loss of the database | Daily backup, restore tested every quarter. Target: lose at most 24 hours of data, be back within 8 hours | Before sharing |

## Roles

| | Viewer | Researcher | Reviewer | Source approver | Administrator |
|---|---|---|---|---|---|
| Read reports and evidence | Yes | Yes | Yes | Yes | Yes |
| Start or cancel a run | | Yes | | | Yes |
| Add documents, quotes, interview notes | | Yes | Yes | | |
| Record a verification | | | Yes | | |
| Approve or reject an opportunity | | | Yes | | |
| Approve or revoke a source | | | | Yes | |
| Change weights, gates, budgets | | | | | Yes |
| Manage users | | | | | Yes |

An administrator cannot approve an opportunity. Changing weights or gates creates a new version, and earlier results keep the version they used.

For the MVP, one local user with the reviewer and approver roles is enough. Sign-in through an existing identity provider is added before anyone else gets access.

## Data protection

| Data | Kept for | Notes |
|---|---|---|
| Page copies | As the source allows, otherwise not kept | Deleted automatically by date |
| Claims, excerpts, hashes, calculations | Life of the project | Needed for audit |
| Interview notes | 90 days, then only anonymised findings | No names or contact details |
| AI call records | 12 months | Contains page text, so the same access rules apply |
| Audit log | Life of the project | |

- Data is encrypted in transit and at rest.
- Personal data is removed before storage and before anything is sent to the AI provider.
- Claude Opus 5.6 requires the provider to keep API data for 30 days. If your policy does not allow that, Claude Opus 5.5 is the alternative.
- Supplier quotes are marked confidential and can be excluded from AI processing.

## What is recorded

Every result can be traced through these IDs: run, task, claim, evidence, snapshot, calculation, model version, prompt version, parameter table version.

One trace covers one run, from the workflow through each AI call to the database write, using OpenTelemetry and shown in Langfuse. Prompts are stored in version control, so a prompt version is a commit.

## What we watch

| Signal | Alert when |
|---|---|
| Cost per run | 80% of budget reached |
| Cost per verified opportunity | Reported for every run, no alert |
| Share of claims verified | Falls 15 points below the average of recent runs |
| Attempts to use a refused source | Any |
| Suspected instruction in web content | Any, with the page quarantined |
| Tasks in NEEDS_REVIEW or BLOCKED | Waiting longer than 3 days |
| Failed tasks | More than 10% in a run |
| Prompt cache use | Below half of input tokens. Research tasks cost almost three times as much with no caching |
| Source terms page changed | Any, and the source is paused |

## Release checks

Every release runs dependency and secret scanning, the injection and restricted-source test cases, and a check that each role is refused what it should be refused. A failure blocks the release.
