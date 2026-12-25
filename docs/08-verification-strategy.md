# H. Verification strategy

> **Not built this way now.** The app reads stored research and has no AI verifier. Checks V7 (second search) and V8 (meaning) have no independent check, so your own review is the only one. See [what is different](12-roadmap.md#what-is-different-from-the-design).

## Principle

Check with code wherever code can decide. Use the AI only to find evidence again and to judge meaning. Use a person for every critical claim.

## The nine checks

| Check | Question | Done by |
|---|---|---|
| V1 Source | Is the source approved, and does the snapshot exist? | Code |
| V2 Quote | Does the excerpt appear word for word in the page that was fetched? | Code |
| V3 Number | Does the claimed value and unit appear in the excerpt, or follow from it by a recorded formula? | Code |
| V4 Scope | Do geography, period and VAT treatment match between claim and source? | Code for labelled fields, AI for the rest |
| V5 Age | Is the source recent enough, and has the rule been replaced? | Code for dates, AI search for replacements |
| V6 Independence | Do the sources trace back to different originals? | Code, with AI suggestions |
| V7 Second search | Does a separate search, without seeing the original source, find the same fact? | AI |
| V8 Meaning | Does the excerpt really support the claim as worded? | AI |
| V9 Recalculation | Does a fresh calculation from stored inputs give the same result? | Code |

V2 runs at the moment of collection, because some licences do not let us keep the page.

V7 matters most for independence. The verifier gets the claim only, not the page or the reasoning behind it, so it cannot simply agree.

## From checks to status

Applied from top to bottom. The first match wins.

| Status | When |
|---|---|
| UNVERIFIED | V1, V2, V3 or V9 fails, or there is no evidence |
| OUTDATED | The source is older than allowed, or a newer rule replaces it |
| CONTRADICTED | A primary source disagrees, or any source disagrees and no primary source supports the claim |
| VERIFIED | All checks pass, with one primary source or two independent ones. Critical claims need a primary source and a person's confirmation |
| PARTIALLY_VERIFIED | Some support, but short of the line above, for example one secondary source or a wider geography |

An outdated claim is kept and linked to the current rule. It is never quietly corrected.

## Confidence

| Level | Rule |
|---|---|
| High | Verified, and the second search found the same fact in a different place |
| Medium | Verified by one route only |
| Low | Everything else |

Confidence comes from these rules. The AI is never asked how sure it is.

## How old a source may be

| Type of claim | Limit |
|---|---|
| Law, tax and licence rules | 30 days after reading |
| Official fees | 90 days after reading |
| Competitor prices | 30 days after publication, or after reading if there is no date |
| Supplier quotes | 90 days, counted the same way |
| Statistics, market sizes and surveys | 24 months after publication |
| Everything else | 24 months after reading |

These limits are proposals. The app applies them each time it runs.

## Spotting copies of the same report

Sources go into one group when any of these is true:

- They name the same original report, dataset or press release.
- Their relevant text is at least 80% the same.
- They give the same unusual figure and none describes its own method.

When in doubt, sources are grouped together. This makes a claim harder to verify, which is the safer mistake. A person can split a group, and the reason is logged.

## Real examples found while preparing this package

These came up during preparation on 25 December 2026 and are now test cases.

| Claim in circulation | Correct handling |
|---|---|
| Small Business Relief ends on 31 December 2026 | OUTDATED. Extended to 31 December 2029 by Decision 131 of 2026 |
| Large businesses must appoint an e-invoicing provider by 31 July 2026 | OUTDATED. Moved to 30 October 2026 by Decision 66 of 2026 |
| The data protection law's executive regulations have been issued | Not verified. One guide says so, others say not, and no official text was found |
| A mainland licence costs AED 7,000 / 12,500 / 38,000 | Not verified. All from set-up agents, no official schedule found |

## What a person checks

- Every critical claim, before approval.
- A random sample of 30 other claims per run, or all of them if there are fewer. If more than one in 20 is wrong, the run is not approved and the cause is investigated.
- The reviewer records a verdict before seeing the system's.

## Limits of this approach

- It checks that a claim matches its source. It cannot prove that the source is right.
- The AI verifier and the AI researcher may share blind spots. The human sample is how we would notice.
- Numbers inside images or charts are not read automatically. A person enters them.
