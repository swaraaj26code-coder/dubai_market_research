# B. Critical architecture review

> **Not built this way now.** The app reads stored research and has no database, workers or AI calls. See [what is different](12-roadmap.md#what-is-different-from-the-design).

The brief is strong on evidence discipline and on keeping arithmetic away from the AI. The problems below are where it conflicts with available data, with UAE rules, or with itself. They are ordered by how much they change the project.

## Findings that change what is possible

### 1. Social media data is mostly unavailable

The brief lists "social media sites of Dubai users" as a source and also says not to use restricted content. In practice the second rule removes most of the first.

- Reddit stopped accepting new public API requests on 31 October 2026 and plans to end the remaining public access in March 2027. Commercial use needs a contract ([CPO Magazine](https://www.cpomagazine.com/digital/reddits-2026-api-changes-what-enterprise-data-and-privacy-teams-need-to-know/)).
- Meta's Content Library is for academic and not-for-profit research ([Meta](https://developers.facebook.com/docs/content-library-and-api/get-access/)).
- TikTok's Research API requires applicants to be independent of commercial interests ([TikTok](https://developers.tiktok.com/products/research-api/)).
- Google's Places policy does not allow storing business names or reviews ([Google](https://developers.google.com/maps/documentation/places/web-service/policies)).

**Decision:** treat social data as unavailable. Consumer evidence comes from interviews, supplier and competitor price lists, published reports and experiments. X remains a possible paid option, on hold until its terms are read.

### 2. Customer validation may need permits, and always needs people

Stage 4 asks for customer acquisition experiments. Software cannot run these alone, and several forms are regulated:

| Activity | Rule found | Effect |
|---|---|---|
| Surveys | Law 28 of 2015 requires a permit for polls run for third parties. Press reports describe it as covering any survey by a private company ([The National](https://www.thenationalnews.com/business/experts-warn-new-dubai-statistics-law-could-affect-transparency-property-sector-1.101259)) | Ask the authority before any survey |
| Cold calls | Prior approval needed, and individuals may not make marketing calls from personal numbers ([Clyde & Co](https://www.clydeco.com/en/insights/2024/07/uae-tightens-telemarketing-regulations-what-you-ne)) | Do not use cold calling as a test |
| Social media promotion | Advertiser permit for individuals. Promoting your own business is reported as exempt ([Gulf News](https://gulfnews.com/living-in-uae/telephone-internet/advertiser-permit-uae-who-needs-it-and-how-to-apply-online-1.500278441)) | Confirm the exemption in writing |
| Taking online orders | A mainland commercial licence with an e-commerce activity is needed ([UAE Government](https://u.ae/en/information-and-services/business/Managing-and-growing-your-business/ecommerce)) | A paid pre-order test needs a licence, or a licensed partner |

**Decision:** the system ends at a validation plan. Experiments are a separate stage run by a person, each with a permit check. Results return to the system as evidence.

### 3. No separate workflow engine is needed

The brief asks for Temporal and LangGraph. Both save progress and resume work, and both add a system to learn, run and update. At this scale, a few runs a week with up to four tasks at once, PostgreSQL can do that job.

**Decision (yours, 25 December 2026):** a plain Python workflow, with its state in the PostgreSQL database the project already needs. No Temporal and no LangGraph. Each agent is an ordinary loop of AI calls and tool calls.

**What we take on:** crash recovery, retries, timers and cancellation become our own code, so they need their own tests. The [supervisor workflow](06-supervisor-workflow.md) keeps this small. Reconsider only if many runs must happen at once across several servers.

### 4. The platform may cost more than the question is worth

If the goal is to choose one business for yourself, the same evidence rules applied by hand to five ideas would give an answer sooner than a platform would. A platform pays off if research is repeated, sold, or run across many sectors.

**Decision:** the roadmap stops after the MVP for a go or no-go decision. The calculation engine, gates and templates built by then are useful even if the platform goes no further.

## Findings that change the design

### 5. An AI supervisor could talk itself past a gate

The brief says the Supervisor must not bypass failed checks. An AI model can be persuaded, including by text in a web page.

**Decision:** the Supervisor is ordinary workflow code. The rules that matter most are also enforced by the database, so a bug in the workflow cannot approve something either.

### 6. "Independent verification" is not independent if it is the same model

A second agent on the same model tends to share the first one's mistakes.

**Decision:** five of the nine checks are plain code and two are partly code. The AI verifier sees only the claim, not the original agent's source or reasoning, and must find evidence again. A person checks every critical claim. A model from another vendor can be added later if evaluation shows shared errors.

### 7. "VERIFIED" means two different things

The brief uses it for a finished task and for a proven claim. A task can pass its checks while its claims turn out false.

**Decision:** three separate state machines: tasks, claims and opportunities. A claim has no editable status. Its status is read from verification records.

### 8. The score counts some things twice

Customer acquisition cost affects both "unit economics" and "acquisition feasibility". Competitor weakness affects both "unmet demand" and "differentiation".

**Decision:** each input metric belongs to one criterion only. The mapping is in the [calculation specification](07-calculation-spec.md). The brief's weights are kept, and they do add up to 100%.

### 9. The 20% demand weight cannot be fully earned from a desk

The brief rightly says complaints, searches, intentions and payments are not equal, but the score does not reflect that.

**Decision:** cap the demand score by the strongest verified signal. Complaints alone cannot exceed 25 out of 100. Competitor sales can reach 75. Only your own paid test can reach 100.

### 10. Fixed counts conflict with "do not force winners"

"Select five" and "evaluate the top three" push the system to fill slots.

**Decision:** all counts are upper limits.

### 11. Lifetime value cannot be known before launch

LTV needs retention data that a new business does not have. An open-ended LTV makes weak ideas look good.

**Decision:** without retention evidence, LTV counts only the first 12 months. It is never open-ended.

### 12. Fifty test cases catch breakage, not small improvements

At 59 cases and a 90% pass rate, the margin of error is about 7.7 percentage points either way. If no failure is seen in 59 cases, the true failure rate could still be about 5%.

**Decision:** use the set to block regressions. Judge prompt changes with paired comparisons and repeated trials, and do not claim small gains.

### 13. Data licences limit commercial use

IMF data needs permission for commercial reuse ([IMF](https://www.imf.org/external/terms.htm)). The Dubai education regulator, KHDA, says its open data is not intended for profit. UN Comtrade needs written permission. World Bank data is free to use with attribution ([World Bank](https://www.worldbank.org/en/about/legal/terms-of-use-for-datasets)).

**Decision:** commercial use is recorded for each source, and the default for any unlisted source is refusal.

### 14. A planted bad idea proves less than it seems

Rejecting a weak idea shows the gates work. It does not show that the system predicts success. Testing on past businesses does not fix this, because the AI model may already know how they turned out.

**Decision:** report the MVP result as "gates work and evidence is traceable". Predictive value can only be judged later, against real experiment outcomes.

## Resulting architecture

```mermaid
flowchart LR
  P[Research profile] --> W[Supervisor workflow<br/>plain Python]
  W --> R[Research worker<br/>one AI worker, four roles]
  R --> C[Collector<br/>checks source registry first]
  C --> E[(Evidence store<br/>PostgreSQL + object storage)]
  R --> E
  E --> V[Verifier<br/>code checks, then AI, then a person]
  V --> E
  E --> F[Calculation engine<br/>Python, no AI]
  F --> G[Gates and scoring<br/>plain code]
  G --> T[Red team<br/>AI + stress tests]
  T --> H[Human approval]
  H --> D[Report]
```

| Layer | First version | Added later, only if needed |
|---|---|---|
| Workflow | Plain Python worker, state in PostgreSQL | More worker processes |
| Backend | Python, FastAPI, Pydantic | |
| Storage | PostgreSQL, local folder for documents | Cloud object storage |
| Search over evidence | PostgreSQL text search | pgvector |
| Collection | Official APIs, plain HTTP, manual upload | Playwright for approved pages that need it |
| Monitoring | OpenTelemetry to Langfuse | |
| AI | Claude Opus 5.6 through the Anthropic SDK | Second vendor for verification |
