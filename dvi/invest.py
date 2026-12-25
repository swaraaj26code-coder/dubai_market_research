"""Investor view of an evaluation: returns, simulation, sensitivity and a recommendation.

Every metric carries its formula, the same formula with the numbers filled in, and the inputs it rests on.
"""

from __future__ import annotations

import random
from decimal import Decimal
from functools import lru_cache
from itertools import pairwise
from math import floor, log10

from . import stored
from .economics import V
from .evaluate import CapitalCase, Evaluation
from .forecast import HORIZON, Forecast, fixed_costs, forecast, steady_volume
from .gates import FAIL, GATES
from .idea import sha256
from .inputs import DRIVERS, FIXED_MONTHLY, SETUP, WHOLE, values
from .report import money, pct
from .scoring import WEIGHTS
from .stress import STRESSES
from .tax import load_params

RUNS, SEED = 500, 2027
LABELS = {
    "cac": "cost to win a customer",
    "gmv": "bookings a month",
    "volume": "sales or new customers a month",
    "churn": "share of customers lost a month",
    "price": "price including VAT",
    "take_rate": "commission",
    "acquisition": "marketing to win customers a month",
    "ramp_months": "months to reach full volume",
    "unit_cost": "cost of goods per order",
    "variable_cost": "cost to serve a customer a month",
    "reachable_volume": "reachable volume a month",
    "vat_share_of_costs": "share of costs that carry VAT",
    "fixed_cost_per_doubling": "extra fixed cost when volume doubles",
    "weeks_to_licence": "weeks to get the licence",
    "e_invoicing": "e-invoicing",
    "office_warehouse": "office or storage",
    "accounting_audit": "accounting and audit",
    "receivable_months": "months until customers pay",
    "equipment_life_months": "months the equipment lasts",
    "contingency_rate": "reserve for surprises",
    "licence_setup": "licence, first year",
    "visas_setup": "visas",
    "other_setup": "other set-up costs",
}
VOLUME_WORD = {"orders": "orders a month", "subscription": "customers", "marketplace": "AED of bookings a month"}


def label(name: str) -> str:
    return LABELS.get(name, name.replace("_", " "))


# --- Returns ----------------------------------------------------------------------------------------


def cash_flows(f: Forecast) -> list[Decimal]:
    """Month 0 is the set-up payment. No funding and no resale value."""
    return [-f.setup_cost, *(r.cash_flow for r in f.rows)]


def irr(flows: list[Decimal]) -> float | None:
    """Yearly rate from monthly flows. None unless running cash turns positive exactly once, so one rate exists."""
    running, total = [], Decimal(0)
    for x in flows:
        total += x
        if total:
            running.append(total > 0)
    if not running or running[0] or not running[-1] or sum(a != b for a, b in pairwise(running)) != 1:
        return None
    npv = lambda rate: sum(float(x) / (1 + rate) ** t for t, x in enumerate(flows))  # noqa: E731
    low, high = 0.0, 10.0
    if npv(high) > 0:
        return None
    for _ in range(80):
        mid = (low + high) / 2
        low, high = (mid, high) if npv(mid) > 0 else (low, mid)
    return (1 + low) ** 12 - 1


def payback_month(f: Forecast) -> int | None:
    """First month from which cumulative cash stays at zero or above."""
    below = [r.index for r in f.rows if r.cumulative_cash < 0]
    if not below:
        return 1
    return None if below[-1] == HORIZON else below[-1] + 1


def profit_month(f: Forecast) -> int | None:
    """First month from which every later month earns a profit before tax."""
    loss = [r.index for r in f.rows if r.ebitda < 0]
    if not loss:
        return 1
    return None if loss[-1] == HORIZON else loss[-1] + 1


def yearly(f: Forecast) -> list[dict]:
    """Five trading years. Tax and VAT payments are inside operating cash flow."""
    out = []
    for y in range(HORIZON // 12):
        rows = f.rows[y * 12 : y * 12 + 12]
        add = lambda field: sum((getattr(r, field) for r in rows), Decimal(0))  # noqa: B023, E731
        capex = f.equipment_cost if y == 0 else Decimal(0)
        operating = add("cash_flow") - (f.setup_cost - f.equipment_cost if y == 0 else 0)
        out.append(
            {
                "revenue": add("revenue"),
                "gross": add("gross"),
                "contribution": add("contribution"),
                "ebitda": add("ebitda"),
                "operating_cash": operating,
                "capex": -capex,
                "free_cash": operating - capex,
                "cumulative": rows[-1].cumulative_cash,
            }
        )
    return out


# --- Simulation and sensitivity -----------------------------------------------------------------------


def _ranges(e: Evaluation) -> dict[str, tuple[Decimal, Decimal, Decimal]]:
    """Lowest, base and highest value of each driver across the three scenarios."""
    out = {}
    for name in DRIVERS[e.idea.model]:
        trio = [e.idea.scenarios[s][name].value for s in ("conservative", "base", "optimistic")]
        out[name] = (min(trio), trio[1], max(trio))
    return out


def question(e: Evaluation) -> tuple:
    """Everything the simulated futures depend on, apart from the tax table."""
    base = tuple(sorted(values(e.idea.scenarios["base"]).items()))
    return e.idea.model, e.idea.start, base, tuple((n, *r) for n, r in _ranges(e).items())


def fingerprint(asked: tuple) -> str:
    p = load_params()
    return sha256([RUNS, SEED, p.version, p.values, asked])


def draw(model: str, start: tuple[int, int], base: tuple, ranges: tuple) -> list[tuple[int, int]]:
    """Cash after five years and money needed for each run, in whole AED. The same seed gives the same answer."""
    dice, p, out = random.Random(SEED), load_params(), []
    for _ in range(RUNS):
        v = dict(base)
        for name, low, mode, high in ranges:
            drawn = dice.triangular(float(low), float(high), float(mode))
            v[name] = Decimal(round(drawn)) if name in WHOLE else Decimal(str(round(drawn, 6)))
        f = forecast(model, v, start, p)
        out.append((round(f.rows[-1].cumulative_cash), round(f.peak_funding_need())))
    return out


@lru_cache(maxsize=64)
def _runs(asked: tuple) -> tuple[tuple[Decimal, Decimal], ...]:
    """Stored ideas were worked out in advance by tools/simulate.py. Your own numbers are worked out here."""
    rows = stored.runs().get(fingerprint(asked)) or draw(*asked)
    return tuple((Decimal(end), Decimal(need)) for end, need in rows)


def simulate(e: Evaluation) -> tuple[tuple[Decimal, Decimal], ...]:
    return _runs(question(e))


def lost_share(runs, capital: Decimal | None = None) -> Decimal:
    """Share of runs that end below zero or, when capital is given, that also run out of it."""
    bad = sum(end < 0 or (capital is not None and need > capital) for end, need in runs)
    return Decimal(bad) / len(runs)


def histogram(runs) -> list[dict]:
    """About 20 equal bins, with zero on an edge so no bin mixes losses and gains."""
    ends = sorted(end for end, _ in runs)
    rough = float(ends[-1] - ends[0]) / 20 or 1.0
    step = 10 ** floor(log10(rough))
    width = next(step * k for k in (1, 2, 5, 10) if step * k >= rough)
    first, last = (floor(float(x) / width) for x in (ends[0], ends[-1]))
    count = [0] * (last - first + 1)
    for x in ends:
        count[floor(float(x) / width) - first] += 1
    return [{"from": (first + i) * width, "to": (first + i + 1) * width, "runs": n} for i, n in enumerate(count)]


def sensitivity(e: Evaluation) -> list[dict]:
    """Five-year cash when one driver moves to its lowest and highest value and the rest stay at base."""
    base, out = values(e.idea.scenarios["base"]), []
    for name, (low, _, high) in _ranges(e).items():
        end = [
            forecast(e.idea.model, base | {name: x}, e.idea.start, e.params).rows[-1].cumulative_cash
            for x in (low, high)
        ]
        out.append({"name": name, "label": label(name), "low": low, "high": high, "at_low": end[0], "at_high": end[1]})
    return sorted(out, key=lambda r: -abs(r["at_high"] - r["at_low"]))


# --- Recommendation -----------------------------------------------------------------------------------


def recommend(e: Evaluation, case: CapitalCase) -> tuple[str, list[str]]:
    """PROCEED needs every gate. PILOT means a small capped test, never full investment."""
    base, failed = e.forecasts["base"], {g.gate_id: g.reason for g in case.gates if g.outcome == FAIL}
    if case.verdict == "PASSED":
        return "PROCEED", ["All seven gates pass."]
    broken = [f"{GATES[g].split(':')[0]}: {failed[g]}." for g in ("RG-1", "RG-2", "RG-4", "RG-5") if g in failed]
    if base.rows[-1].cumulative_cash < 0:
        broken.append(f"Even the base case is AED {money(-base.rows[-1].cumulative_cash)} short after five years.")
    if broken:
        return "REJECT", [*broken, "More money would not fix this."]
    need = base.peak_funding_need()
    if need > case.capital:
        return "HOLD", [f"The base case needs AED {money(need)}, more than AED {money(case.capital)}."]
    rest = [f"{GATES[g.gate_id].split(':')[0]}: {g.reason}." for g in case.gates if g.outcome != "PASS"]
    return "PILOT", ["The base case returns its money, but not every gate passes.", *rest]


# --- Metrics --------------------------------------------------------------------------------------------


def _inputs(e: Evaluation, names) -> list[dict]:
    base = e.idea.scenarios["base"]
    return [
        {
            "name": n,
            "label": label(n),
            "value": base[n].value,
            "unit": base[n].unit,
            "basis": base[n].basis,
            "claim": base[n].claim,
            "note": base[n].note,
        }
        for n in names
        if n in base
    ]


def _market(e: Evaluation, claims: dict[str, dict], spec: dict, title: str) -> dict:
    if "missing" in spec:
        return {"label": title, "value": None, "unit": "AED", "note": spec["missing"]}
    unit, total, steps, used, names = e.forecasts["base"].unit, Decimal(1), [], [], []
    for f in spec["factors"]:
        if c := claims.get(f):
            if c["status"] == "CONTRADICTED" or c["supported"] is False:
                return {"label": title, "value": None, "unit": "AED", "note": f"It relied on {f}, which was rejected."}
            x = Decimal(c["value"])
            steps.append(f"{money(x)}{ {'PERCENT': '%', 'USD': ' USD'}.get(c['unit'], '') } ({f})")
            if c["unit"] == "USD":
                x *= e.params["usd_to_aed"]
                steps.append(f"{e.params['usd_to_aed']} AED per USD (P-15)")
            total *= x / 100 if c["unit"] == "PERCENT" else x
            used.append(f)
        elif f == "net_revenue":
            total *= unit.net_revenue
            steps.append(f"{money(unit.net_revenue, 2)} net revenue per sale")
            names += [n for n in ("price", "take_rate", "refund_rate", "return_rate") if n in e.idea.scenarios["base"]]
        elif f in e.idea.scenarios["base"]:
            total *= e.idea.scenarios["base"][f].value
            steps.append(f"{money(e.idea.scenarios['base'][f].value)} {label(f)}")
            names.append(f)
        else:
            total *= Decimal(f)
            steps.append(f"{f} months")
    return {
        "label": title,
        "value": total,
        "unit": "AED",
        "formula": "Each factor multiplied together",
        "steps": f"{' × '.join(steps)} = AED {money(total)}",
        "inputs": _inputs(e, names),
        "claims": used,
        "note": spec["says"],
    }


def metrics(e: Evaluation, claims: list[dict], memo: dict) -> dict[str, dict]:
    known, model = {c["id"]: c for c in claims}, e.idea.model
    base, cautious = e.forecasts["base"], e.forecasts["conservative"]
    v: V = values(e.idea.scenarios["base"])
    unit, need, end, fixed = base.unit, base.peak_funding_need(), base.rows[-1].cumulative_cash, fixed_costs(v)
    years, month = yearly(base), base.rows[-1]
    drivers, out = DRIVERS[model], {}

    def add(key, title, value, shape, formula, steps, names=drivers, note="", used=()):
        out[key] = {
            "label": title,
            "value": value,
            "unit": shape,
            "formula": formula,
            "steps": steps,
            "inputs": _inputs(e, names),
            "claims": list(used),
            "note": note,
        }

    market = memo["market"]
    out["tam"] = _market(e, known, market["tam"], "Total market a year (TAM)")
    out["sam"] = _market(e, known, market["sam"], "Market you could serve (SAM)")
    out["som"] = _market(e, known, market["som"], "Share this plan assumes (SOM)")
    if g := known.get(market["growth"] or ""):
        out["growth"] = {
            "label": "Market growth a year",
            "value": Decimal(g["value"]) / 100,
            "unit": "SHARE",
            "formula": "Taken directly from the source",
            "steps": g["text"],
            "inputs": [],
            "claims": [g["id"]],
            "note": "",
        }
    else:
        out["growth"] = {
            "label": "Market growth a year",
            "value": None,
            "unit": "SHARE",
            "note": market["growth_missing"],
        }

    setup = sum((v[n] for n in SETUP), Decimal(0))
    add(
        "setup",
        "Money needed before opening",
        base.setup_cost,
        "AED",
        "Licence, visas, equipment and other set-up + contingency + VAT that cannot be reclaimed",
        f"{money(setup)} + {pct(v['contingency_rate'])} contingency + VAT on the {pct(v['vat_share_of_costs'])} "
        f"of costs that carry it = AED {money(base.setup_cost)}",
        (*SETUP, "contingency_rate", "vat_share_of_costs"),
    )
    add(
        "capex",
        "Equipment (capital expenditure)",
        base.equipment_cost,
        "AED",
        "Equipment + VAT that cannot be reclaimed",
        f"{money(v['equipment'])} + VAT = AED {money(base.equipment_cost)}",
        ("equipment", "vat_share_of_costs"),
    )
    add(
        "opex",
        "Fixed running costs a month",
        fixed,
        "AED",
        "Sum of eleven monthly costs",
        " + ".join(money(v[n]) for n in FIXED_MONTHLY) + f" = AED {money(fixed)}",
        FIXED_MONTHLY,
    )
    add(
        "need",
        "Total money needed, base case",
        need,
        "AED",
        "Lowest point of cumulative cash over 60 months",
        f"Cumulative cash falls to AED {money(-need)}, so AED {money(need)} must be available",
    )
    add(
        "losses",
        "Start-up losses and stock to fund",
        need - base.setup_cost,
        "AED",
        "Total money needed − money needed before opening",
        f"{money(need)} − {money(base.setup_cost)} = AED {money(need - base.setup_cost)}",
    )
    add(
        "need_cautious",
        "Total money needed, cautious case",
        cautious.peak_funding_need(),
        "AED",
        "Lowest point of cumulative cash over 60 months, with cautious inputs",
        f"Cumulative cash falls to AED {money(-cautious.peak_funding_need())}",
        note="If the cautious case never turns a profit, this is five years of losses. You would stop before that.",
    )
    first = cautious.rows[11].cumulative_cash
    add(
        "loss_12",
        "Loss if you stop after a year, cautious case",
        max(Decimal(0), -first),
        "AED",
        "Cumulative cash after 12 months, with cautious inputs",
        f"AED {money(first)} after month 12",
        note="Assumes nothing is recovered by selling equipment or stock.",
    )
    test = cautious.rows[2].cumulative_cash
    add(
        "pilot",
        "Limit for a first test",
        max(Decimal(0), -test),
        "AED",
        "Set-up + first three months of losses, with cautious inputs",
        f"AED {money(test)} after month 3",
    )
    add(
        "revenue_3",
        "Revenue in year 3",
        years[2]["revenue"],
        "AED",
        "Sum of months 25 to 36",
        f"AED {money(years[2]['revenue'])}",
    )
    add(
        "ebitda_3",
        "Profit in year 3, before tax",
        years[2]["ebitda"],
        "AED",
        "Revenue − variable costs − cost to win customers − fixed costs (EBITDA)",
        f"{money(years[2]['contribution'])} − {money(years[2]['contribution'] - years[2]['ebitda'])} fixed "
        f"costs and VAT that cannot be reclaimed = AED {money(years[2]['ebitda'])}",
        (*drivers, *FIXED_MONTHLY),
    )
    gross = month.gross / month.revenue if month.revenue else Decimal(0)
    add(
        "gross_margin",
        "Gross margin",
        gross,
        "SHARE",
        "(Revenue − " + ("cost of goods" if model == "orders" else "cost to serve customers") + ") ÷ revenue",
        f"{money(month.gross)} ÷ {money(month.revenue)} = {pct(gross)}, in month 60",
    )
    add(
        "contribution_margin",
        "Contribution margin",
        unit.margin,
        "SHARE",
        "(Net revenue − variable costs) ÷ net revenue, before the cost to win a customer",
        f"{money(unit.contribution, 2)} ÷ {money(unit.net_revenue, 2)} = {pct(unit.margin)}",
    )
    be, reach = unit.break_even, v["reachable_volume"]
    add(
        "break_even",
        "Volume needed to break even",
        be,
        "COUNT",
        "Fixed monthly costs ÷ contribution per sale",
        "Each sale loses money, so no volume is enough"
        if be is None
        else f"{money(be)} {VOLUME_WORD[model]}, against {money(reach)} assumed reachable",
        (*drivers, *FIXED_MONTHLY, "reachable_volume"),
        note=VOLUME_WORD[model],
    )
    add(
        "full_volume",
        "Volume when fully running",
        steady_volume(model, v),
        "COUNT",
        "New customers a month ÷ share lost a month" if model == "subscription" else "Planned monthly volume",
        f"{money(steady_volume(model, v))} {VOLUME_WORD[model]}",
        ("volume", "gmv", "churn"),
        note=VOLUME_WORD[model],
    )
    pm = profit_month(base)
    add(
        "profit_month",
        "Profitable every month from",
        pm,
        "MONTH",
        "First month after which EBITDA is never negative",
        f"Month {pm}" if pm else "Some later months still lose money, so there is no such month",
        note="" if pm else "Not within five years",
    )
    pb = payback_month(base)
    add(
        "payback",
        "Money returned by",
        pb,
        "MONTH",
        "First month after which cumulative cash stays above zero",
        f"Month {pb}" if pb else f"Cumulative cash is still AED {money(end)} after month 60",
        note="" if pb else "Not within five years",
    )
    add(
        "cash_5",
        "Cash generated after five years",
        end,
        "AED",
        "Sum of all monthly cash flows, less set-up",
        f"AED {money(end)}, before any funding. No resale value",
    )
    timing = f"Before opening {money(-base.setup_cost)}" + "".join(
        f"; year {n} {money(y['free_cash'] + (base.setup_cost if n == 1 else 0))}" for n, y in enumerate(years, start=1)
    )
    add(
        "roi",
        "Five-year return on money put in",
        base.roi(),
        "SHARE",
        "Cash after 60 months ÷ total money needed",
        f"{money(end)} ÷ {money(need)} = {pct(base.roi())}. Cash by year in AED: {timing}",
        note="Total over five years, not per year. The founder's pay is already deducted.",
    )
    rate = irr(cash_flows(base))
    add(
        "irr",
        "IRR a year",
        None if rate is None else Decimal(str(round(rate, 4))),
        "SHARE",
        "The yearly rate at which all 61 monthly cash flows add up to zero",
        "The base case never returns the money, so no rate exists"
        if end <= 0
        else "Cash changes direction more than once, so no single rate exists"
        if rate is None
        else f"Monthly flows, shown by year in AED: {timing}",
        note="Not available: the base case does not return the money"
        if end <= 0
        else "Very sensitive to timing, because little money is tied up for a short time. No resale value.",
    )
    if unit.ltv_12 is not None:
        add(
            "ltv",
            "Value of a customer in 12 months",
            unit.ltv_12,
            "AED",
            "Contribution per sale × sales in 12 months",
            f"AED {money(unit.ltv_12, 2)}",
        )
        add("cac", "Cost to win a customer", v["cac"], "AED", "Input", f"AED {money(v['cac'])}", ("cac",))
        add(
            "ltv_cac",
            "Customer value ÷ cost to win",
            unit.ltv_to_cac,
            "RATIO",
            "12-month value ÷ cost to win",
            f"{money(unit.ltv_12, 2)} ÷ {money(v['cac'])} = {money(unit.ltv_to_cac, 2)}",
        )
    else:
        add(
            "cac",
            "Marketing to win customers a month",
            v["acquisition"],
            "AED",
            "Input",
            f"AED {money(v['acquisition'])}",
            ("acquisition",),
        )

    runs = simulate(e)
    lost, ends = lost_share(runs), sorted(x for x, _ in runs)
    caution = "Not a real-world probability: the ranges are mostly assumptions, and inputs are drawn independently."
    add(
        "loss_share",
        "Simulated futures that lose money",
        lost,
        "SHARE",
        f"Runs that end below zero after five years ÷ {RUNS:,} runs",
        f"{money(lost * RUNS)} ÷ {RUNS:,} = {pct(lost)}. Each run draws every driver between its cautious and "
        "optimistic value, most often near base",
        note=caution,
    )
    add(
        "median",
        "Middle simulated result after five years",
        ends[RUNS // 2],
        "AED",
        "Half of the runs end above this and half below",
        f"AED {money(ends[RUNS // 2])}",
        note=caution,
    )
    add(
        "bad_case",
        "One in ten simulated futures ends below",
        ends[RUNS // 10],
        "AED",
        "10th percentile of cash after five years",
        f"AED {money(ends[RUNS // 10])}",
        note=caution,
    )

    checked = e.evidence.critical_statuses + e.evidence.material_statuses
    good = checked.count("VERIFIED")
    add(
        "confidence",
        "Claims fully verified",
        Decimal(good) / len(checked) if checked else Decimal(0),
        "SHARE",
        "Verified claims ÷ all critical and material claims",
        f"{good} ÷ {len(checked)}",
        (),
        used=[c["id"] for c in claims if c["criticality"] != "CONTEXT"],
    )
    return out


# --- What the pages need ----------------------------------------------------------------------------------


def cases(e: Evaluation) -> list[dict]:
    runs, out = simulate(e), []
    for c in e.cases:
        word, why = recommend(e, c)
        need = e.forecasts["conservative"].peak_funding_need()
        out.append(
            {
                "capital": c.capital,
                "supplied": c.supplied,
                "verdict": c.verdict,
                "recommendation": word,
                "reasons": why,
                "gates": [
                    {"id": g.gate_id, "name": GATES[g.gate_id], "outcome": g.outcome, "reason": g.reason}
                    for g in c.gates
                ],
                "risk": c.risk[0],
                "risk_why": c.risk[1],
                "runway": {s: f.cash_out_month(c.capital) for s, f in e.forecasts.items()},
                "at_risk": min(c.capital, need),
                "lost_share": lost_share(runs, c.capital),
                "score": c.score,
                "scores": [
                    {"name": k.replace("_", " "), "weight": w, "points": c.scores[k]} for k, w in WEIGHTS.items()
                ],
            }
        )
    return out


def card(key: str, about: str, e: Evaluation, claims: list[dict], memo: dict) -> dict:
    """One idea in a list."""
    inputs = e.idea.scenarios["base"].values()
    return {
        "id": key,
        "name": e.idea.name,
        "about": about,
        "model": e.idea.model,
        "start": "{}-{:02}".format(*e.idea.start),
        "memo": {k: x for k, x in memo.items() if k != "market"},
        "metrics": metrics(e, claims, memo),
        "cases": cases(e),
        "evidence_inputs": sum(i.basis == "evidence" for i in inputs),
        "inputs": len(inputs),
    }


def _risks(e: Evaluation) -> list[dict]:
    """Severity compares the monthly effect of the linked stress test with fixed monthly costs."""
    fixed, out = fixed_costs(values(e.idea.scenarios["base"])), []
    names = {s.id: s.label for s in STRESSES}
    for r in e.idea.risks:
        impact = e.stress_ebitda[r.stress] - e.stress_ebitda["BASE"] if r.stress else None
        share = -impact / fixed if impact is not None and fixed else None
        severity = (
            "NOT_MEASURED"
            if share is None
            else "HIGH"
            if share >= Decimal("0.25")
            else "MEDIUM"
            if share >= Decimal("0.1")
            else "LOW"
        )
        out.append(
            {
                "category": r.category.replace("_", " "),
                "description": r.description,
                "likelihood": r.likelihood,
                "severity": severity,
                "impact": impact,
                "test": names.get(r.stress),
                "critical": r.critical,
                "mitigation": r.mitigation,
                "residual": r.residual,
                "warning_sign": r.warning_sign,
            }
        )
    return out


def detail(e: Evaluation) -> dict:
    """The extra depth behind one idea."""
    ranges, base = _ranges(e), e.idea.scenarios["base"]
    warnings = [
        f"The {s} case grows to {money(top)}, above the {money(reach)} {VOLUME_WORD[e.idea.model]} called reachable."
        for s, f in e.forecasts.items()
        if (top := max(r.volume for r in f.rows)) > (reach := e.idea.scenarios[s]["reachable_volume"].value)
    ]
    return {
        "series": {s: [-f.setup_cost, *(r.cumulative_cash for r in f.rows)] for s, f in e.forecasts.items()},
        "yearly": {s: yearly(f) for s, f in e.forecasts.items()},
        "scenarios": {
            s: {
                "need": f.peak_funding_need(),
                "cash_5": f.rows[-1].cumulative_cash,
                "roi": f.roi(),
                "payback": payback_month(f),
            }
            for s, f in e.forecasts.items()
        },
        "histogram": histogram(simulate(e)),
        "sensitivity": sensitivity(e),
        "risks": _risks(e),
        "warnings": warnings,
        "stress": [
            {
                "id": s.id,
                "label": s.label,
                "monthly": e.stress_ebitda[s.id],
                "cash_5": e.stressed[s.id].rows[-1].cumulative_cash,
            }
            for s in STRESSES
        ],
        "base_inputs": [
            i | ({"low": ranges[i["name"]][0], "high": ranges[i["name"]][2]} if i["name"] in ranges else {})
            for i in _inputs(e, base)
        ],
        "unconfirmed_rules": sorted(d["label"] for d in e.params.unconfirmed()),
    }


def allocate(e: Evaluation, amount: Decimal) -> dict:
    """What an amount becomes in each scenario. Money that runs out early is counted as fully lost."""
    ends = {}
    for s, f in e.forecasts.items():
        out = f.cash_out_month(amount)
        ends[s] = {"runs_out": out, "end": Decimal(0) if out is not None else amount + f.rows[-1].cumulative_cash}
    return {"amount": amount, "ends": ends, "lost_share": lost_share(simulate(e), amount)}
