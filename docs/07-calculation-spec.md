# G. Financial, risk and ranking specification

Everything here is calculated in Python. The AI may suggest which verified claim supports an input. It never produces a result.

## Ground rules

- Decimal arithmetic, rounded to AED 0.01 only when displayed. Tests compare rounded values.
- Monthly periods. All amounts exclude VAT unless the name says otherwise.
- Every input has a unit, a scenario and a basis: evidence, founder input or illustrative.
- A missing input stops the calculation. It is never treated as zero.
- Foreign prices are converted at a recorded rate and date.
- Everything is stored and calculated in AED. The page shows rupees at a fixed 26 per dirham, set by the founder on 25 December 2026. It is not the market rate. Claims, quotes and worked formulas stay in the currency of their source.

## Formulas

| ID | Result | Formula |
|---|---|---|
| F-01 | Net price | Price including VAT ÷ 1.05 if VAT-registered, otherwise the full price |
| F-02 | Net revenue | Orders × net price × (1 − return rate) |
| F-03 | Product cost | Orders × unit cost × (1 − return rate × share recovered) |
| F-04 | Delivery | Orders × delivery cost × (1 + return rate) |
| F-05 | Payment fees | Orders × (price including VAT × fee % + fixed fee). Not recovered on returns |
| F-06 | Contribution per order | (F-02 − F-03 − F-04 − F-05 − packaging) ÷ orders |
| F-07 | CAC | All acquisition spending, including salaries and tools ÷ new customers |
| F-08 | Contribution after acquisition | F-06 − CAC ÷ orders per customer |
| F-09 | Break-even orders | Fixed costs ÷ F-08, rounded up. "Never" if F-08 is zero or less |
| F-10 | LTV over h months | Sum for t = 0 to h−1 of monthly margin × (1 − churn)^t. h is 12 without retention evidence, otherwise 36 |
| F-11 | Payback | First month in which cumulative margin after churn reaches CAC |
| F-12 | GMV | Value of all orders placed through the marketplace |
| F-13 | Marketplace revenue | GMV × (1 − refund rate) × take rate |
| F-14 | Marketplace gross profit | F-13 − payment fees on GMV − platform variable costs |
| F-15 | Contribution profit | Gross profit − acquisition and promotions |
| F-16 | EBITDA | Contribution profit − fixed operating costs, including a market-rate founder salary |
| F-17 | Net income | EBITDA − depreciation − interest − corporate tax |
| F-18 | Closing cash | Opening cash + receipts − payments − equipment − VAT paid − tax paid, by payment date |
| F-19 | Peak funding need | Lowest point of cumulative cash, before any funding, plus contingency |
| F-20 | Runway | Cash ÷ average monthly net outflow over the last three months |
| F-21 | ROI | (Cumulative cash returned − cash invested) ÷ cash invested. No resale value is assumed |

Cost lines required in every model: licence and set-up, office or warehouse, staff, founder pay, visas, health insurance, end-of-service gratuity, technology, marketing, inventory, payment fees, delivery, returns, insurance, accounting and audit, e-invoicing provider, taxes, working capital, contingency. A line may be zero only with a stated reason.

## UAE parameters

Stored in a dated table. Every calculation records which version it used.

| ID | Rule | Status on 25 December 2026 |
|---|---|---|
| P-01 | VAT is 5%. Registration is mandatory above AED 375,000 of taxable supplies and imports, voluntary above AED 187,500 | Read on the [Ministry of Finance page](https://mof.gov.ae/en/public-finance/tax/vat/) |
| P-02 | VAT test looks back 12 months or forward 30 days | Search extract of a secondary guide. Read the tax authority text |
| P-03 | Corporate tax is 0% on taxable income up to AED 375,000 and 9% above | [Cabinet Decision 116 of 2022](https://mof.gov.ae/wp-content/uploads/2023/04/Cabinet-Decision-No-116-of-2022-on-the-annual-Taxable-Income-subject-to-Corporate-Tax.pdf), read as an extract |
| P-04 | Small Business Relief: revenue up to AED 3 million, tax periods ending on or before 31 December 2029 | [Ministerial Decision 131 of 2026](https://mof.gov.ae/wp-content/uploads/2026/08/Ministerial-Decision-No.-131-of-2026-Amending-Certain-Provisions-of-Ministerial-Decision-No.-73-of-2023-on-Small-Business-Relief-for-the-Purposes-of-Federal-Decree-Law-No.-47-of-2022-EN.pdf), read in full |
| P-05 | Relief is lost for good once revenue passes AED 3 million in any period. A year with relief can neither create nor use a tax loss, but earlier losses are kept | [Tax authority guide, 2023](https://tax.gov.ae/DataFolder/Files/Guides/CT/Small%20Business%20Relief%20Guide%20-%20EN%20-%2027%2008%202023.pdf), read. Check for a newer edition |
| P-06 | Earlier losses can offset at most 75% of taxable income | [Corporate Tax Law](https://mof.gov.ae/wp-content/uploads/2022/12/Federal-Decree-Law-No.-47-of-2022-EN.pdf), Article 37, read as an extract |
| P-07 | A Qualifying Free Zone Person gets neither Small Business Relief nor the 0% band. Most dealings with individual consumers are excluded from its 0% rate | Guide read, plus an extract of [Decision 229 of 2025](https://mof.gov.ae/wp-content/uploads/2025/09/EN-Ministerial-Decision-No.-229-of-2025-Regarding-Qualifying-Activities-and-Excluded-Activities.pdf) |
| P-08 | E-invoicing for revenue below AED 50 million: appoint a provider by 31 March 2027, live on 1 July 2027. Sales only to consumers are outside it | [Decision 244 of 2025 as amended](https://mof.gov.ae/en/about-us/initiatives/einvoicing/), read as an extract |
| P-09 | A Dubai free-zone company can buy a mainland permit: AED 5,000 for six months | [DET release](https://www.dubaidet.gov.ae/en/newsroom/press-releases/new-growth-for-investors), read as an extract |
| P-10 | Gratuity accrues at 21 days of basic pay per year for five years, then 30 | Vendor guides only. Unverified |
| P-11 | Health insurance is mandatory in all emirates | Premium unverified: sources differ widely |
| P-12 | Licence and visa costs | Unverified: published figures conflict |
| P-13 | VAT returns are filed every three months | General knowledge. Unverified |
| P-14 | Corporate tax is due nine months after the tax period ends | General knowledge. Unverified |
| P-15 | One US dollar is AED 3.6725 | General knowledge. Unverified |

Two consequences for the forecasts:

- Small Business Relief ends inside a five-year forecast that starts in 2027. Years ending in 2030 and 2031 must be taxed normally.
- Claiming relief in a loss-making first year can cost money, because the loss is then lost. The engine compares claiming and not claiming for every year and picks the lowest total tax (reference case R-4).

A consumer business in a free zone should not be modelled at 0% tax by default.

## Choices made while building S1

The formulas above left these points open. Each one changes results, so please check them.

| Point | What the engine does |
|---|---|
| Contingency | Treated as spent at set-up |
| ROI | Cumulative cash after 60 months ÷ peak funding need |
| VAT before registration | VAT paid on costs is lost. It can only be reclaimed after registration |
| VAT and tax due after month 60 | Charged in month 60, so cash is not overstated |
| Tax periods | Calendar years. A first or last part-year is taxed as its own period |
| Free-zone 0% rate | Not modelled. Standard corporate tax always applies |
| LTV ÷ CAC for orders | Uses 12-month customer value |
| Payback for orders | First order in month 1, repeat orders spread evenly over months 2 to 12 |
| Payback for marketplaces | Must be supplied. Without it the acquisition score is missing |
| Risk class | Also looks at the base case, not only the stress tests |
| Regulation score | Uses weeks to licence only. The number of approvals is not scored yet |
| Evidence confidence | Counts critical and material claims |

## Scenarios

Conservative, base and optimistic change these inputs together: volume, price, CAC, repeat rate, supplier cost and ramp-up time. Ranges come from evidence where it exists. Where it does not, the range is illustrative and says so.

The 60-month view shows yearly ranges only. Monthly figures that far ahead would suggest accuracy that does not exist.

## Stress tests

Each is applied alone to the base case. Example business: R-1 below at 1,500 orders a month.

| Test | Change | EBITDA per month (AED) |
|---|---|---|
| Base | | −24,675.00 |
| S-1 | Orders −30% | −27,772.50 |
| S-2 | CAC +50% | −74,675.00 |
| S-3 | Fixed operating costs +20% | −31,675.00 |
| S-4 | Orders per customer 1.8 → 1.4 | −53,246.43 |
| S-5 | Supplier cost +10% | −37,770.00 |
| S-6 | New competitor: price −5% and CAC +20% | −58,531.25 |
| S-7 | Compliance +AED 5,000 a month | −29,675.00 |

S-1 to S-3 use the sizes in the brief. The sizes of S-4 to S-7 are my starting proposals.

S-4 means a different change for each business model: half of repeat orders are lost (1.8 → 1.4 above), subscription churn rises by half, or a marketplace spends 25% more on acquisition to hold the same GMV.

## Returns and the recommendation

Added on 25 December 2026 for the investor dashboard, in [invest.py](../dvi/invest.py).

| Result | Rule |
|---|---|
| IRR | Yearly rate at which the set-up payment and 60 monthly cash flows add up to zero. Shown only if the running cash total turns positive exactly once. No resale value |
| Money returned by | First month from which the running cash total stays at zero or above |
| Simulated futures | 500 runs from a fixed seed. The six main inputs are drawn separately, each between its cautious, base and optimistic value. The share that loses money shows how fragile a plan is. It is not a probability of failure, because the ranges are mostly assumptions |
| Market size | Product of claims and inputs listed in [memos.json](../dvi/data/memos.json). Shown as "Not available" if one is missing |

| Recommendation | Rule, in this order |
|---|---|
| Proceed | All seven gates pass |
| Reject | Legal, volume or unit economics gate is broken, a claim was found false, or the base case is still short after five years |
| Hold | The base case needs more than the available capital |
| Pilot | The base case returns its money and fits the capital, but not every gate passes. A capped test only |

The original design kept simulation off until inputs had measured ranges. The dashboard request asked for it, so it is on, with the label above.

## Discovery score

Added on 25 December 2026 for the research directive, in [discover.py](../dvi/discover.py). It ranks every idea in [opportunities.json](../dvi/data/opportunities.json). It is not a chance of success.

Claude rates each idea from 0 to 100 on the eight criteria you set, using this scale:

| Criterion | Weight | Low | Middle | High |
|---|---|---|---|---|
| Customer demand | 20% | 0: nobody asks. 25: complaints only | 50: a clear need, payment unproven | 75: people pay for a near substitute. 100: your own paid orders |
| Market size and growth | 10% | 25: a few hundred buyers | 50: thousands | 75: tens of thousands, and growing |
| Room left by competitors | 15% | 0: a strong firm does exactly this | 50: rivals miss a clear group | 100: nobody serves it |
| Revenue and profit | 20% | 0: a price war | 50: normal margins for a service | 100: high margins and repeat income |
| Little capital needed | 10% | 0: more than AED 500,000 | 50: about AED 300,000 | 100: up to AED 100,000 |
| Easy to run | 10% | 0: licences, staff and work round the clock | | 100: one person can run it |
| Room to grow and defend | 10% | 0: each sale needs another person | | 100: software serves everyone |
| Rules and licences | 5% | 0: not allowed | 50: a normal licence and one unconfirmed approval | 100: confirmed that no approval is needed |

Rules, applied by code:

- **No usable claim, no more than 50.** A criterion without a claim behind it cannot earn more than 50 points.
- **A forecast replaces two ratings.** Profit is the average of the margin points (10% margin is 0, 60% is 100) and the share of simulated futures that do not lose money. Capital is 100 points up to AED 100,000 and 0 from AED 500,000, in a straight line.
- **A rejected forecast limits the total to 54.**
- **Less than one point means nothing.** Ideas with the same rounded score are ordered by their evidence.

Three more results stand next to the score and are never mixed into it:

| Result | Rule |
|---|---|
| Evidence | For each criterion, its weight × the strength of its best claim: verified 100, partly verified from an original source 75, second-hand 50, none 0 |
| Risk | Average of six risks: demand, competition, rules, money, delivery and another crisis. Low is 0, medium 50, high 100 |
| Rank with other weights | Best and worst rank when each weight is halved and then raised by half, one at a time. That gives 16 variations |

| Score | Class |
|---|---|
| 85 to 100 | Highly recommended |
| 70 to 84 | Recommended |
| 55 to 69 | Promising, validate further |
| 40 to 54 | Exploratory opportunity |
| Below 40 | Low priority, keep under observation |

The shortlist holds the 20 best ideas with at least one usable claim behind demand. No idea is ever deleted. A person's check changes the strength of a claim, so it can change scores and ranks at once.

## Risk register and risk class

Each risk has: category (the eleven in the brief), description, basis for likelihood (a claim ID, or "judgement"), effect in AED from the matching stress test, mitigation, owner, what remains after mitigation, and a warning sign to watch.

| Class | Rule |
|---|---|
| High | Any single stress test runs out of cash within 12 months, or any critical risk has no mitigation |
| Medium | Cash runs out within 24 months under any single stress test |
| Low | Neither applies |

## Rejection gates

Applied before scoring. One failure is enough.

| Gate | Rejected when |
|---|---|
| RG-1 Legal | The activity cannot be licensed for this founder, or depends on data or conduct that is not permitted |
| RG-2 Evidence | Any critical claim is not verified |
| RG-3 Demand | There is no verified evidence of actual payment, either to competitors or in your own test |
| RG-4 Volume | Break-even volume is above the reachable volume |
| RG-5 Unit economics | Contribution after acquisition is zero or negative in the base case |
| RG-6 Capital | Peak funding need in the conservative case is above available capital |
| RG-7 Resilience | Any single stress test runs out of cash within 6 months with the planned funding |

RG-2 and RG-3 lead to `NEEDS_REVIEW` when the evidence is missing, and to rejection when the evidence is against the idea.

## Attractiveness score

This is the score from the first brief. The command-line report still shows it. The web app uses the [discovery score](#discovery-score) instead, because this one gives no total until demand is verified and the founder's skills are known.

Weights are those in the brief and total 100%. Each metric is used once.

| Criterion | Weight | Metric used | 0 points | 100 points |
|---|---|---|---|---|
| Verified demand | 20% | Size of reachable paid demand ÷ break-even volume | 1× | 5× |
| Unmet demand | 15% | Verified gaps in competitors' offers, rated by rubric | None | Several, confirmed by customers |
| Unit economics | 20% | Contribution before acquisition ÷ net revenue | 10% | 60% |
| Capital efficiency | 10% | Peak funding need ÷ available capital | 100% | 20% |
| Acquisition | 10% | Months to recover CAC | 18 | 3 |
| Regulation and operations | 10% | Weeks to licence | 26 weeks | 2 weeks |
| Differentiation | 5% | How hard the advantage is to copy, by rubric | Copied in weeks | Protected or slow to copy |
| Scalability | 5% | Extra fixed cost per doubling of volume | 100% | 10% |
| Execution | 5% | Required skills and hours the founder already has | Few | All |

Scores between the end points are linear. The end points are proposals for you to adjust.

The demand score is capped by the strongest verified signal: complaints 25, search interest 35, stated intention 50, payments to competitors 75, payments to you 100.

Three results are always shown side by side and never merged:

1. **Attractiveness:** 0 to 100.
2. **Risk class:** high, medium or low.
3. **Evidence confidence:** share of critical and material claims that are verified, with the count.

**Ranking stability.** Each of the nine weights is halved and then raised by half, one at a time, with the rest rescaled. That gives 18 rankings. Any opportunity whose position changes in one or more is marked unstable, and the weight responsible is named. Equal scores are shown as a tie.

## Reference calculations

The engine must reproduce these exactly. They were computed independently of any future engine code. All inputs are invented for testing and say nothing about a real market.

**R-1 Online shop.** Price AED 210 including VAT, unit cost 90, delivery 18, returns 5%, 60% of returned stock value recovered, payment fee 2.5% + AED 1, packaging 4, CAC 120, 1.8 orders per customer, fixed costs 35,000 a month.

| Result | Value |
|---|---|
| Net price | AED 200.00 |
| Contribution per order | AED 73.55 (38.71% of net revenue) |
| Contribution after acquisition | AED 6.88 |
| LTV ÷ CAC | 1.10 |
| Break-even ignoring acquisition | 476 orders a month |
| True break-even | 5,085 orders a month |

A healthy-looking 38.71% margin hides a business that needs over ten times the volume it first appears to need.

**R-2 Marketplace.** Orders worth AED 1,000,000, refunds 4%, take rate 12%, payment fees 2.5% of GMV, platform costs 10,000, acquisition 40,000, fixed costs 90,000.

| Result | Value |
|---|---|
| Revenue | AED 115,200 |
| Gross profit | AED 80,200 |
| Contribution | AED 40,200 |
| EBITDA | −AED 49,800 |
| GMV needed to break even | AED 1,552,106.43 |

Treating GMV as revenue would show a profit of AED 795,000 instead of a loss of AED 49,800.

**R-3 Corporate tax without relief.** Taxable income 375,000 → 0. 500,000 → AED 11,250. 1,200,000 → AED 74,250.

**R-4 When to claim Small Business Relief.** Revenue 800,000, 2,000,000, 2,900,000, 3,600,000 and profit −300,000, 250,000, 700,000, 900,000 for 2027 to 2030.

| Choice | Total tax over four years |
|---|---|
| Claim in 2027, 2028 and 2029 | AED 47,250 |
| Claim in 2028 and 2029 only | AED 20,250 |
| Claim in 2029 only | AED 37,125 |
| Never claim | AED 66,375 |

**R-5 VAT registration.** Sales of AED 20,000 in month 1, growing 10% a month. The 12-month total is AED 370,623.34 after month 11 and AED 427,685.68 after month 12, so registration is triggered in month 12.

**R-6 Runway.** Cash 250,000, set-up 60,000, contingency 15% of set-up, monthly outflow 22,000. Runway is 8.23 months.

**R-7 Subscription.** AED 300 a month, 80% margin, 8% monthly churn, CAC 900.

| Result | Value |
|---|---|
| LTV over 12 months | AED 1,897.00 (2.11 × CAC) |
| LTV over 36 months | AED 2,850.90 (3.17 × CAC) |
| Open-ended LTV, not used | AED 3,000.00 (3.33 × CAC) |
| Payback | Month 5 |

**R-8 Ranking.** Three test opportunities, criteria in the order of the table above.

| | Criteria scores | Total |
|---|---|---|
| TEST-A | 70, 60, 75, 40, 55, 70, 50, 90, 60 | 64.50 |
| TEST-B | 60, 65, 65, 85, 60, 65, 45, 50, 70 | 64.00 |
| TEST-C | 45, 50, 40, 70, 50, 80, 40, 40, 65 | 51.75 |

TEST-A and TEST-B swap places in 4 of the 18 variations: demand halved, unit economics halved, scalability halved, and capital efficiency raised by half. Both are marked unstable.
