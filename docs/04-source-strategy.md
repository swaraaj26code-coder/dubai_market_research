# D. Source registry and data acquisition strategy

The registry itself is [sources.csv](../dvi/data/sources.csv). It holds 99 sources: 37 in use, 21 on hold and 41 refused. A person must confirm each status. The statuses are proposals, not approvals.

## The main result

Source permission, not software, sets the pace.

The claims come from 36 publishers whose sites allow automated visits. How far their terms were checked:

| Terms | Publishers |
|---|---|
| Read, and no ban on automated reading found | 20, including the Ministry of Finance and the World Bank |
| Searched by keyword, and no ban found | 5 |
| No terms page found | 9 |
| Could not be read | 2: Stripe and Urban Company |

The app uses short quotes with a link from all of them until you decide.

The 41 refused sources:

| Reason | Sources |
|---|---|
| Their terms forbid automated reading | 23 |
| The site turned an automated visit away | 11 |
| Use is limited to personal or non-commercial purposes, needs a contract, or may not be stored | 7 |

An early version of the app used three sites whose terms turned out to forbid it: the Indian stock exchange, Property Finder and GlobalPETS. Their claims were removed.

The most valuable source, Data.Dubai, needs a person to register and read its licence.

**First five to unblock:** Data.Dubai (SRC-001), Federal Tax Authority (SRC-003, whose terms allow non-commercial use only), Dubai Department of Economy and Tourism (SRC-005), the federal and Dubai law portals (SRC-007, SRC-008), and the employment ministry (SRC-009).

## How a source gets approved

1. Add it to the registry with status `PENDING_REVIEW`. The CSV column `proposed_status` shows HOLD for these.
2. A person reads the terms and records the link, the date, allowed fields, whether copies may be kept, how long, and whether commercial use is allowed.
3. The source approver sets it to `APPROVED` or `DENIED`.
4. Approval lapses after 12 months, or sooner if the terms page changes. The collector stores a hash of the terms page and checks it on each run.

Any domain not in the registry is refused. Web search may be used to discover pages, but a page can become evidence only after its domain is approved.

## Order of collection methods

1. Official API or bulk download.
2. Official PDF or page, fetched slowly with plain HTTP.
3. A document uploaded by a person.
4. Browser automation, only for an approved source whose terms allow automated access and whose pages need it.

If a page returns a login, CAPTCHA, block page or refusal, collection stops for that source. The task becomes `BLOCKED`, the limitation goes into the report, and the registry's alternative is suggested. On 25 December 2026 both Data.Dubai and the Department of Economy and Tourism website refused an automated request, so this rule already applies to two key sources.

## Limits

| Setting | Default |
|---|---|
| Requests per source | 6 per minute, one at a time |
| Robots file | Followed |
| Identification | A generic client name. No personal contact details without your approval |
| Page size | 10 MB, then the task needs review |
| Excerpt length | 300 characters unless the source sets another limit |
| Stored copy | Off unless the terms allow it |

## What is recorded

| Level | Fields |
|---|---|
| Source (once) | ID, organisation, address, type, primary or secondary, access method, permission, terms link and date, allowed fields, copy and retention rules, rate limit, quality grade |
| Snapshot (every fetch) | Page address, publication date, retrieval time, content hash, copy location if allowed, deletion date |

## Quality grades

| Grade | Meaning | Can support a critical claim? |
|---|---|---|
| A | Issuing authority or original publisher | Yes |
| B | Original publisher with a commercial interest, or a method that is only partly described | Material claims only |
| C | Secondary report that names its source | Only as a pointer to the original |
| D | Unknown method, anonymous or user-generated | Context only |

## Personal data and copyright

- The UAE data protection law, Federal Decree-Law 45 of 2021, is in force. Its executive regulations had not been published according to checks in November and December 2026, though one guide says otherwise. The design assumes the law applies in full and avoids personal data altogether.
- Names, phone numbers, email addresses and account handles are removed before anything is stored.
- Facts and figures are stored with short excerpts and a link. Full pages are kept only where the terms allow it.
- Whether UAE cybercrime law reaches scraping of public pages is untested, according to the commentary found. The design relies on permission rather than on that question.
