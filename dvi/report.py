"""Plain-language Markdown report. Every number comes from the engine."""

from __future__ import annotations

from collections import Counter
from decimal import ROUND_HALF_UP, Decimal

from .evaluate import Evaluation
from .gates import FAIL, GATES, RISK_CATEGORIES
from .inputs import DRIVERS
from .scoring import WEIGHTS
from .stress import STRESSES

UNIT_NAMES = {"orders": "orders", "subscription": "customers", "marketplace": "AED of GMV"}


def money(x: Decimal | None, places: int = 0) -> str:
    if x is None:
        return "not applicable"
    q = x.quantize(Decimal(1).scaleb(-places), ROUND_HALF_UP)
    return f"{q + 0:,.{places}f}"


def pct(x: Decimal | None) -> str:
    return "not applicable" if x is None else f"{money(x * 100, 1)}%"


def cell(text: object) -> str:
    return " ".join(str(text).split()).replace("|", "\\|")


def table(head: list[str], rows: list[list[object]]) -> list[str]:
    line = lambda c: "| " + " | ".join(cell(x) for x in c) + " |"  # noqa: E731
    return [line(head), "|" + "---|" * len(head), *map(line, rows), ""]


def render(e: Evaluation) -> str:
    idea, base = e.idea, e.forecasts["base"]
    unit, what = base.unit, UNIT_NAMES[idea.model]
    out = [f"# {cell(idea.name)}", ""]

    out += ["## Verdict", ""]
    rows = []
    for c in e.cases:
        failed = [f"{g.gate_id} {GATES[g.gate_id].split(':')[0]}" for g in c.gates if g.outcome == FAIL]
        opened = [g.gate_id for g in c.gates if g.outcome not in ("PASS", FAIL)]
        why = (
            f"failed {', '.join(failed)}" if failed else f"open: {', '.join(opened)}" if opened else "all gates passed"
        )
        rows.append([f"AED {money(c.capital)}", c.verdict.replace("_", " ").lower(), why, c.risk[0].lower(),
                     "not available" if c.score is None else money(c.score, 1)])  # fmt: skip
    out += table(["Capital", "Verdict", "Why", "Risk class", "Attractiveness"], rows)
    if not e.cases[0].supplied:
        out += ["You did not give your capital, so three illustrative amounts were tested. They are not about you.", ""]
    statuses = e.evidence.critical_statuses + e.evidence.material_statuses
    n, good = len(statuses), statuses.count("VERIFIED")
    if n:
        out += [f"Evidence confidence: {good} of {n} critical and material claims verified.", ""]
    if not e.evidence.critical_statuses:
        out += ["No critical claims are recorded, so nothing here can be approved yet.", ""]

    out += ["## What one sale earns", ""]
    rows = [
        ["Net revenue per unit", f"AED {money(unit.net_revenue, 2)}"],
        ["Contribution before acquisition", f"AED {money(unit.contribution, 2)} ({pct(unit.margin)})"],
        ["Contribution after acquisition", f"AED {money(unit.after_acquisition, 2)}"],
        [f"Break-even {what} a month", "never" if unit.break_even is None else money(unit.break_even)],
        ["Same, if acquisition were free",
         "never" if unit.break_even_ignoring_acquisition is None else money(unit.break_even_ignoring_acquisition)],
        [f"Reachable {what} a month", money(idea.scenarios["base"]["reachable_volume"].value)],
    ]  # fmt: skip
    if unit.ltv_12 is not None:
        rows.append(["12-month customer value ÷ acquisition cost", f"{money(unit.ltv_to_cac, 2)}"])
        rows.append(["Acquisition cost recovered in", f"month {unit.payback_month}" if unit.payback_month else "never"])
    out += table(["Measure, base scenario", "Value"], rows)

    out += ["## Scenarios", ""]
    rows = []
    for name, f in e.forecasts.items():
        cash = [money(f.rows[month - 1].cumulative_cash) for month in (12, 36, 60)]
        rows.append([name, money(f.peak_funding_need()), *cash, pct(f.roi()), f.vat_month or "not reached"])
    out += table(["Scenario", "Funding need", "Cash after 12 months", "36 months", "60 months", "60-month ROI",
                  "VAT registration triggered in month"], rows)  # fmt: skip
    out += ["Cash is cumulative, in AED, before any funding. A negative figure is money you would have put in.", ""]

    out += ["## Yearly forecast, base scenario (AED)", ""]
    out += table(
        ["Year", "Months", "Revenue", "EBITDA", "Corporate tax", "Net income", "Cumulative cash"],
        [[y.year, y.months] + [money(x) for x in (y.revenue, y.ebitda, y.tax, y.net_income, y.cumulative_cash)]
         for y in base.by_year()],
    )  # fmt: skip
    claimed = ", ".join(map(str, base.tax.relief_years)) or "no year"
    out += [f"Lowest-tax choice: claim Small Business Relief in {claimed}. Confirm with a tax adviser.", ""]

    out += ["## Stress tests", ""]
    capital = e.cases
    rows = [["Base", "", money(e.stress_ebitda["BASE"])] + [_cash_out(base, c.capital) for c in capital]]
    rows += [[s.id, s.label, money(e.stress_ebitda[s.id])] + [_cash_out(e.stressed[s.id], c.capital) for c in capital]
             for s in STRESSES]  # fmt: skip
    out += table(["Test", "Change", "EBITDA in a full month (AED)"]
                 + [f"Cash lasts with AED {money(c.capital)}" for c in capital], rows)  # fmt: skip

    out += ["## Gates", ""]
    for c in e.cases:
        out += [f"With AED {money(c.capital)}:", ""]
        rows = [[f"{g.gate_id} {GATES[g.gate_id]}", g.outcome.replace("_", " ").lower(), g.reason] for g in c.gates]
        out += table(["Gate", "Result", "Reason"], rows)

    out += ["## Attractiveness", ""]
    rows = []
    for k, w in WEIGHTS.items():
        earned = ["missing" if c.scores[k] is None else money(c.scores[k], 1) for c in e.cases]
        rows.append([k.replace("_", " "), f"{w}%", *earned])
    out += table(["Criterion", "Weight"] + [f"Points with AED {money(c.capital)}" for c in e.cases], rows)
    if any(c.score is None for c in e.cases):
        out += ["No total is given while a criterion is missing. A missing score is not a zero.", ""]

    out += ["## Risks", ""]
    if idea.risks:
        out += table(["Category", "Risk", "Basis for likelihood", "Effect per month (AED)", "Mitigation", "Owner",
                      "What remains", "Warning sign"],
                     [[r.category.replace("_", " "), r.description, r.likelihood_basis,
                       money(e.stress_ebitda[r.stress] - e.stress_ebitda["BASE"]) if r.stress else "not measured",
                       r.mitigation or "none", r.owner, r.residual, r.warning_sign] for r in idea.risks])  # fmt: skip
    if absent := [c.replace("_", " ") for c in RISK_CATEGORIES if c not in {r.category for r in idea.risks}]:
        out += [f"Not assessed: {', '.join(absent)}.", ""]
    for c in e.cases:
        out.append(f"- With AED {money(c.capital)}: {c.risk[0].lower()} risk, {c.risk[1]}")
    out.append("")

    out += ["## What this rests on", ""]
    basis = Counter(i.basis for i in idea.scenarios["base"].values())
    out.append(
        f"- Base inputs: {basis['evidence']} from evidence, {basis['founder_input']} from you, "
        f"{basis['illustrative']} illustrative."
    )
    weak = [d for d in DRIVERS[idea.model] if idea.scenarios["base"][d].basis == "illustrative"]
    if weak:
        out.append(f"- Key inputs without evidence: {', '.join(weak)}.")
    for name, f in e.forecasts.items():
        most, reach = max(r.volume for r in f.rows), idea.scenarios[name]["reachable_volume"].value
        if most > reach:
            out.append(f"- Warning: the {name} scenario grows to {money(most)}, above the {money(reach)} {what} "
                       "you call reachable, so it looks better than it should.")  # fmt: skip
    if missing := idea.profile.missing():
        out.append(f"- Profile fields not supplied: {', '.join(missing)}.")
    out.append(f"- UAE rules version {e.params.version}. Not yet read in full in an official text: "
               + "; ".join(sorted(f"{d['name']} ({d['id']})" for d in e.params.unconfirmed())) + ".")  # fmt: skip
    out += [
        "- Standard corporate tax rules are used. The 0% rate for a Qualifying Free Zone Person is not modelled.",
        "- Contingency is treated as spent. VAT paid before registration is treated as lost.",
        "- This is a calculation, not legal, tax or investment advice.",
        "",
    ]
    return "\n".join(out)


def _cash_out(f, capital: Decimal) -> str:
    month = f.cash_out_month(capital)
    return "all 60 months" if month is None else "set-up not covered" if month == 0 else f"until month {month}"
