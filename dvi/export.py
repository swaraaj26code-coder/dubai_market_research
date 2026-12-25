"""Excel model of one idea. Returns are live formulas over the monthly cash flows."""

from __future__ import annotations

import io

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .evaluate import Evaluation
from .invest import cash_flows
from .stored import INR_PER_AED, Source

FONT, BLUE, GREEN = "Arial", "0000FF", "008000"
AED, SHARE = "#,##0;(#,##0);-", "0.0%;(0.0%);-"
FORMAT = {"AED": AED, "SHARE": SHARE, "RATIO": "0.00", "MONTH": "0", "COUNT": "#,##0"}
BASIS = {"evidence": "Source", "founder_input": "Your figure", "illustrative": "Assumption"}


def _put(ws, row: int, values: list, *, bold=False, color=None, formats: list | None = None) -> None:
    for i, x in enumerate(values, start=1):
        c = ws.cell(row, i, x)
        # Quotes come from outside pages. Only text written by this module may act as a formula.
        if isinstance(x, str) and x.startswith("=") and not color:
            c.data_type = "s"
        c.font = Font(name=FONT, size=10, bold=bold, color=color if color and i > 1 else None)
        c.alignment = Alignment(vertical="top", wrap_text=isinstance(x, str) and len(x) > 30)
        if formats and i <= len(formats) and formats[i - 1]:
            c.number_format = formats[i - 1]


def _sheet(wb: Workbook, title: str, head: list[str], widths: list[int], note: str):
    ws = wb.create_sheet(title)
    _put(ws, 1, [note])
    ws["A1"].alignment = Alignment(wrap_text=False)
    _put(ws, 3, head, bold=True)
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
        if i <= len(head):
            ws.cell(3, i).fill = PatternFill("solid", fgColor="E8EEEC")
    ws.freeze_panes = "B4"
    return ws


def workbook(e: Evaluation, card: dict, detail: dict, claims: list[dict], sources: dict[str, Source]) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    names = {"conservative": "Cautious", "base": "Base", "optimistic": "Optimistic"}
    case = card["cases"][-1]

    ws = _sheet(
        wb,
        "Summary",
        ["Measure", "Cautious", "Base", "Optimistic", "How it is calculated"],
        [38, 16, 16, 16, 70],
        f"{card['name']}. All amounts in AED. Returns are formulas over the Cash flow sheet.",
    )
    # Cash flow sheet: month 0 is row 4, month 60 is row 64. Flow and running total per scenario.
    flow = {"conservative": ("C", "D"), "base": ("E", "F"), "optimistic": ("G", "H")}
    rows = [
        ("Total money needed", "=-MIN('Cash flow'!{t}4:{t}64)", AED, "Lowest point of cumulative cash"),
        ("Cash after 36 months", "='Cash flow'!{t}40", AED, "Cumulative cash in month 36"),
        ("Cash after 60 months", "='Cash flow'!{t}64", AED, "Cumulative cash in month 60. No resale value"),
        ("Five-year return", "=IF({c}4>0,{c}6/{c}4,0)", SHARE, "Cash after 60 months ÷ total money needed"),
        (
            "IRR a year",
            '=IF({c}6>0,IFERROR((1+IRR(\'Cash flow\'!{f}4:{f}64,0.05))^12-1,"none"),"none")',
            SHARE,
            "Yearly rate from the monthly cash flows. None when the money is not returned",
        ),
        (
            "Month the money is returned",
            "=IF({c}6<0,\"none\",SUMPRODUCT(MAX(('Cash flow'!{t}4:{t}64<0)*'Cash flow'!$A$4:$A$64))+1)",
            "0",
            "First month after which cumulative cash stays above zero",
        ),
    ]
    for r, (title, formula, shape, how) in enumerate(rows, start=4):
        cells = [formula.format(c=c, f=flow[s][0], t=flow[s][1]) for c, s in zip("BCD", flow, strict=True)]
        _put(ws, r, [title, *cells], color=GREEN if "Cash flow" in formula else "000000", formats=[None] + [shape] * 3)
        _put_text(ws, r, 5, how)
    _put(ws, 11, ["The app's own result, to compare"], bold=True)
    app = detail["scenarios"]
    for r, (title, key, shape) in enumerate(
        (
            ("Total money needed", "need", AED),
            ("Cash after 60 months", "cash_5", AED),
            ("Five-year return", "roi", SHARE),
            ("Month the money is returned", "payback", "0"),
        ),
        start=12,
    ):
        cells = ["none" if app[s][key] is None else app[s][key] for s in flow]
        _put(ws, r, [title, *cells], formats=[None] + [shape] * 3)
    _put(ws, 17, ["Recommendation", case["recommendation"].capitalize()], bold=True)
    _put_text(ws, 17, 5, f"With AED {case['capital']:,.0f}. {' '.join(case['reasons'])}")
    _put(ws, 18, ["Simulated futures that lose money", card["metrics"]["loss_share"]["value"]], formats=[None, SHARE])
    _put_text(ws, 18, 5, card["metrics"]["loss_share"]["note"])
    _put(ws, 20, ["Rupees for 1 AED", INR_PER_AED], color=BLUE)
    _put_text(ws, 20, 5, "The rate you chose, not the market rate. Change it here")
    for r, title, row in ((21, "Total money needed, in rupees", 4), (22, "Cash after 60 months, in rupees", 6)):
        _put(ws, r, [title, *(f"={c}{row}*$B$20" for c in "BCD")], color="000000", formats=[None] + [AED] * 3)
    _put_text(
        ws,
        24,
        1,
        "This is a calculation, not legal, tax or investment advice. Change numbers in the app and "
        "download again: the Inputs sheet does not feed the monthly rows, which include VAT and tax rules.",
    )

    ws = _sheet(
        wb,
        "Cash flow",
        [
            "Month",
            "Trading year",
            "Cautious, flow",
            "Cautious, total",
            "Base, flow",
            "Base, total",
            "Optimistic, flow",
            "Optimistic, total",
        ],
        [9, 13] + [18] * 6,
        "AED. Flows (blue) come from the app and include VAT and corporate tax. Totals are formulas.",
    )
    flows = {s: cash_flows(e.forecasts[s]) for s in flow}
    for m in range(61):
        r = m + 4
        _put(ws, r, [m, None if m == 0 else (m - 1) // 12 + 1])
        for s, (f, t) in flow.items():
            ws[f"{f}{r}"], ws[f"{t}{r}"] = flows[s][m], f"={f}{r}" if m == 0 else f"={t}{r - 1}+{f}{r}"
            ws[f"{f}{r}"].font, ws[f"{t}{r}"].font = Font(name=FONT, size=10, color=BLUE), Font(name=FONT, size=10)
            ws[f"{f}{r}"].number_format = ws[f"{t}{r}"].number_format = AED

    lines = {
        "revenue": "Revenue",
        "gross": "Gross profit",
        "contribution": "Contribution after winning customers",
        "ebitda": "EBITDA",
        "operating_cash": "Operating cash flow, after tax",
        "capex": "Capital expenditure",
    }
    ws = _sheet(
        wb,
        "Five years",
        ["AED", *(f"Year {y}" for y in range(1, 6)), "Three years", "Five years"],
        [38] + [15] * 7,
        "Trading years, not calendar years. Set-up costs fall in year 1.",
    )
    r = 4
    for s, title in names.items():
        _put(ws, r, [f"{title} case"], bold=True)
        top = r + 1
        for i, (key, text) in enumerate(lines.items(), start=top):
            _put(ws, i, [text, *(y[key] for y in detail["yearly"][s])], color=BLUE, formats=[None] + [AED] * 5)
            _put_totals(ws, i)
        last = top + len(lines)
        _put(
            ws,
            last,
            ["Free cash flow", *(f"={c}{last - 2}+{c}{last - 1}" for c in "BCDEF")],
            color="000000",
            formats=[None] + [AED] * 5,
        )
        _put_totals(ws, last)
        r = last + 2

    ws = _sheet(
        wb,
        "Inputs",
        ["Input", "Value, base", "Unit", "Basis", "Claim", "Lowest used", "Highest used", "Note"],
        [40, 14, 16, 14, 9, 14, 14, 60],
        "Base case. Assumptions are not findings.",
    )
    for r, i in enumerate(detail["base_inputs"], start=4):
        shape = "0.0%" if i["unit"] == "share" else "#,##0.##"
        _put(
            ws,
            r,
            [
                i["label"].capitalize(),
                i["value"],
                i["unit"],
                BASIS[i["basis"]],
                i["claim"],
                i.get("low"),
                i.get("high"),
                i["note"],
            ],
            formats=[None, shape, None, None, None, shape, shape],
        )
        ws.cell(r, 2).font = Font(name=FONT, size=10, color=BLUE)
        if i["basis"] == "illustrative":
            ws.cell(r, 2).fill = PatternFill("solid", fgColor="FFFF00")

    ws = _sheet(
        wb,
        "Metrics",
        ["Metric", "Value", "Formula", "With the numbers", "Note"],
        [40, 16, 50, 70, 60],
        "Values from the app. Base case unless the name says otherwise.",
    )
    for r, m in enumerate(card["metrics"].values(), start=4):
        _put(
            ws,
            r,
            [
                m["label"],
                "Not established" if m["value"] is None else m["value"],
                m.get("formula"),
                m.get("steps"),
                m["note"],
            ],
            formats=[None, FORMAT[m["unit"]]],
        )

    ws = _sheet(
        wb,
        "Risks",
        [
            "Risk",
            "What could happen",
            "Likelihood, a judgement",
            "Severity",
            "Effect a month (AED)",
            "Mitigation",
            "What remains",
            "Warning sign",
        ],
        [22, 50, 16, 14, 16, 45, 35, 35],
        "Severity compares the effect of a stress test with fixed monthly costs.",
    )
    for r, x in enumerate(detail["risks"], start=4):
        _put(
            ws,
            r,
            [
                x["category"].capitalize(),
                x["description"],
                x["likelihood"].capitalize().replace("_", " "),
                x["severity"].capitalize().replace("_", " "),
                x["impact"],
                x["mitigation"],
                x["residual"],
                x["warning_sign"],
            ],
            formats=[None] * 4 + [AED],
        )

    ws = _sheet(
        wb,
        "Evidence",
        [
            "Claim",
            "Statement",
            "Status",
            "Organisation",
            "Quote",
            "Address",
            "Published",
            "Period",
            "Area",
            "Read on",
            "Page",
        ],
        [8, 45, 18, 24, 60, 50, 13, 18, 10, 13, 7],
        "Each quote was found word for word on the page.",
    )
    r = 4
    for c in claims:
        for x in c["evidence"]:
            _put(
                ws,
                r,
                [
                    c["id"],
                    c["text"],
                    c["status"].replace("_", " ").capitalize(),
                    sources[x["source_id"]].organisation,
                    x["excerpt"],
                    x["url"],
                    x["published_on"] or "Not stated",
                    c["period"] or "Not stated",
                    c["geography"],
                    x["fetched_on"],
                    x.get("page"),
                ],
            )
            r += 1

    for ws in wb:
        ws.page_setup.orientation, ws.page_setup.fitToHeight, ws.sheet_properties.pageSetUpPr.fitToPage = (
            "landscape",
            0,
            True,
        )
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def _put_text(ws, row: int, column: int, text: str) -> None:
    c = ws.cell(row, column, text)
    c.font, c.alignment = Font(name=FONT, size=10), Alignment(vertical="top", wrap_text=column > 1)


def _put_totals(ws, row: int) -> None:
    for column, last in (("G", "D"), ("H", "F")):
        ws[f"{column}{row}"] = f"=SUM(B{row}:{last}{row})"
        ws[f"{column}{row}"].font, ws[f"{column}{row}"].number_format = Font(name=FONT, size=10, bold=True), AED
