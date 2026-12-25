# M. Design system

For designers and developers who change the look of the app. The tokens live in one place, the top of [app.css](../dvi/static/app.css). Change a value there and every page follows.

## Colour

The direction is institutional soft minimalism with editorial financial type, Scandinavian clarity, a quiet pastel palette, and evidence before results:

- **Evidence first.** The overview shows how much is verified and how much is assumed right after the answer. Each dossier says it under the title, and the ranking has an evidence column.
- **Editorial.** Headlines and key figures are in a serif. Memo headings stand in a left column on a wide screen, like a printed report.
- **Few boxes.** The opening of the overview has no panel. The four answers are one ruled strip.

Soft pastel backgrounds with dark, readable text.

| Token | Hex | Use |
|---|---|---|
| `--accent` | #647C9B Soft Slate Blue | Active tab, focus ring, sliders |
| `--brand` / `--brand-dark` | #536A88 / #465B77 | Buttons and links / hover and selected text |
| `--tint` | #E8EFF7 Powder Blue | Selected page, capital panel, "Pilot only" |
| `--mist` | #EEEAF7 Mist Lavender | Two secondary panels: the sliders and "How far to trust this" |
| `--good-bg` / `--mint` | #E5F0E8 Sage Green / #DCEFEA Muted Mint | Passed and verified / the "What it could earn" answer |
| `--wait-bg` | #F8F0D9 Soft Butter | Warnings, waiting for a check |
| `--bad-bg` | #F5E6E6 Dusty Rose | Losses, failed checks, high risk |
| `--page` / `--card` | #F8F9FB / #FFFFFF | Background / cards, sidebar, tables |
| `--ink` / `--soft` | #344054 Charcoal Slate / #5B677A | Main text / labels and notes |
| `--line` / `--neutral` | #E8EAF0 Soft Border / #8792A3 | Dividers / input borders, chart axes |

Text needs a contrast of 4.5 to 1. Two colours in the brief are below that, so words use a slightly darker shade:

| Brief colour | Contrast on white | Used instead for text | Its contrast |
|---|---|---|---|
| Soft Slate Blue #647C9B | 4.29 | `--brand` #536A88 | 5.55 |
| Muted Grey #788496 | 3.79 | `--soft` #5B677A | 5.73 |

Words on a pastel pill use `--good` #3F6B52 (5.23), `--wait` #7A5F1E (5.30) and `--bad` #9A4B4F (4.96).

Rules:

- Rose is a loss or a failed check. Sage and mint are a result that earns money, or a passed check. They never mean "attractive".
- "Pilot only" is blue, because it is neither a pass nor a fail.
- A colour never stands alone. Every pill has a word and every chart has a legend and a table.
- Most cards stay white. Tint one only when the colour says something.

Pastels are too pale for thin lines and bars, so charts use muted, deeper versions:

| Chart token | Hex | Use |
|---|---|---|
| `--base`, `--cautious`, `--optimistic` | #5383C0, #B8822F, #8B70C2 | The three cases. Easy to tell apart with common colour blindness |
| `--success`, `--danger`, `--warning` | #2F9488, #C9686C, #B8822F | Gains, losses, hold. Gains and losses can look alike to some colour-blind readers, so they always sit on opposite sides of a line and have a legend |

| Status | Pill |
|---|---|
| Verified | Sage |
| Partly verified | Butter |
| Estimated | Powder blue |
| Rejected, out of date | Rose |
| Assumption, not enough evidence | Grey |

## Type, spacing and shape

Source Serif 4 for page titles, section headings and large figures. Inter for everything else, tables and charts included. The serif has no rupee sign, so that one character may come from another font. Both are stored in the app, so no outside font service is called, and both use the Open Font License ([Inter](../dvi/static/inter-license.txt), [Source Serif](../dvi/static/serif-license.txt)).

| Element | Desktop | Phone | Weight |
|---|---|---|---|
| Page title, serif | 34px, 42px on the overview | 27px | 500 |
| Section heading, serif | 24px, 20px in a memo | 21px, 20px in a memo | 500 |
| Card heading | 15px | 15px | 600 |
| Main figure, serif | 28 to 36px | 23 to 30px | 500 |
| Body | 14px, 15px in a memo | 14px | 400 |
| Table | 13px | 13px, as cards | 400 |
| Notes | 12 to 13px | 12px | 400 |

Spacing tokens are `--s1` to `--s12`: 4, 8, 12, 16, 20, 24, 32, 40 and 48px. Corners are 6px for buttons and cards and 8px for inputs. The answers strip has square corners. Only the drawer and chart tips have a shadow.

## Layout

| Width | Navigation | Content |
|---|---|---|
| Up to 599px | Bar at the bottom, 56px header | One column, tables become cards |
| 600 to 1023px | 72px icon rail, 64px header | Two columns. Below 900px tables become cards, except the few that scroll sideways |
| 1024px and up | 248px sidebar, 64px header | Up to 1440px wide |

A table also becomes cards on a wide screen when a column would get less than 88px. Findings, Evidence and each dossier have tabs that stay in view while you scroll.

The header has one switch, AED or Rupees. It is a pair of radio buttons, saved in the browser. It changes every amount a person reads or types, and nothing that is stored.

## Components

In [ui.js](../dvi/static/ui.js) and [charts.js](../dvi/static/charts.js). Each takes plain data and returns an element.

| Component | What it does |
|---|---|
| `badge(recommendation)` | Proceed, Pilot only, Hold or Reject, with an icon |
| `pill(kind)`, `level(rating)` | Evidence status, risk rating |
| `mark(kind)` | Small dot and words under a figure: what it rests on. The [seven labels](05-evidence-schema.md#labels-in-the-app) and three more: calculated, your figure, out of date |
| `table(columns, rows, options)` | `sort` makes headings into sort buttons, `sums` marks total rows, `scroll` keeps a wide table wide |
| `metric(m)`, `fig(m)` in [app.js](../dvi/static/app.js) | A figure that opens its formula, inputs and sources in the drawer |
| `aed(n)`, `exact(n)`, `inWords(text)` | Amounts in the chosen currency: short, in full, and inside a sentence |
| `share(title, parts)` in [app.js](../dvi/static/app.js) | A thin bar with words under it: how much of a whole is backed by evidence |
| `funnel(ideas)` in [app.js](../dvi/static/app.js) | The path from 112 ideas to a decision, each step a link |
| `cashCurve`, `matrix`, `tornado`, `spread` | Charts. Each states its area, period, unit, source, method and date. In `matrix`, a name that does not fit is left out and the caption says so |

The drawer slides in on the right on a desktop and is a bottom sheet on a phone.

## Left out on purpose

| Item in the brief | Why |
|---|---|
| Figma file and prototype | Needs a Figma account connection. The running app is the prototype, and the tables above can be entered as Figma variables |
| Profile and notifications | There is no sign-in. The header shows the number of claims waiting for a check instead |
| Date selector | There is only one research date, so the header shows it |
| "More" menu on phones | All six pages fit in the bottom bar |
| Map, treemap, market-growth line, competitor bubbles | No evidence was collected for them, and an invented chart would mislead |
