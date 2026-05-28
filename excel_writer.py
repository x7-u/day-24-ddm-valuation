"""Day 24. DDM Excel writer."""
from __future__ import annotations

import datetime as dt
import logging
import math
import re
from io import BytesIO
from pathlib import Path

from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

log = logging.getLogger(__name__)

CCY_FMT_4 = "0.0000"
GBP_FMT = '"GBP "#,##0.00'
PCT_FMT = "0.00%"

TEAL = "FF1F5F6B"
GOLD = "FFB68B2E"
INK = "FF1E1F25"
RED = "FF9E2E2A"
GREY_LIGHT = "FFEEEEE6"

THIN = Font(name="Georgia", size=10, color=INK)
BOLD = Font(name="Georgia", size=10, bold=True, color=INK)
H1 = Font(name="Georgia", size=18, bold=True, color="FFFFFFFF")
H2 = Font(name="Georgia", size=13, bold=True, color="FFFFFFFF")
SMALL = Font(name="Arial", size=9, bold=True, color="FFFFFFFF")

TEAL_FILL = PatternFill("solid", fgColor=TEAL)
GOLD_FILL = PatternFill("solid", fgColor=GOLD)
GREY_FILL = PatternFill("solid", fgColor=GREY_LIGHT)


def _slug(s: str) -> str:
    s = (s or "").strip().lower()
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    return s or "company"


def _autosize(ws, max_col: int) -> None:
    for col_idx in range(1, max_col + 1):
        letter = get_column_letter(col_idx)
        longest = 0
        for cell in ws[letter]:
            v = cell.value
            if v is None: continue
            longest = max(longest, len(str(v)))
        ws.column_dimensions[letter].width = min(max(12, longest + 2), 55)


def _set_row(ws, row, values, font=None, fill=None, fmts=None):
    for i, v in enumerate(values, 1):
        c = ws.cell(row=row, column=i, value=v)
        if font: c.font = font
        if fill: c.fill = fill
        if fmts and i - 1 < len(fmts) and fmts[i - 1]:
            c.number_format = fmts[i - 1]


def _write_summary(wb: Workbook, analysis, charts: dict[str, Path]) -> None:
    ws = wb.active
    ws.title = "Summary"
    r = analysis.result

    ws.merge_cells("A1:D1")
    c = ws.cell(row=1, column=1, value=f"DDM VALUATION  /  {r.company_name}")
    c.font = H1; c.fill = TEAL_FILL
    c.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 30

    ws.cell(row=2, column=1, value=f"Ticker: {r.ticker or 'n/a'}").font = BOLD
    ws.cell(row=2, column=3, value=f"Currency: {r.base_currency}").font = BOLD
    ws.cell(row=3, column=1,
             value=f"Generated {dt.datetime.now().strftime('%Y-%m-%d %H:%M')}").font = THIN

    rows = [
        ("D0 (current dividend)",        r.d0,                      CCY_FMT_4),
        ("High growth rate (g1)",        r.high_growth_rate,        PCT_FMT),
        ("High growth years (N1)",       r.high_growth_years,       "#,##0"),
        ("Transition years (N2)",        r.transition_years,        "#,##0"),
        ("Terminal growth (g_term)",     r.terminal_growth_rate,    PCT_FMT),
        ("Cost of equity (Ke)",          r.cost_of_equity,          PCT_FMT),
        ("Terminal value (at end of explicit)",
                                          r.terminal_value if math.isfinite(r.terminal_value) else "inf",
                                          CCY_FMT_4 if math.isfinite(r.terminal_value) else None),
        ("PV of terminal value",
                                          r.pv_terminal_value if math.isfinite(r.pv_terminal_value) else "inf",
                                          CCY_FMT_4 if math.isfinite(r.pv_terminal_value) else None),
        ("Intrinsic value per share",    r.intrinsic_value_per_share, CCY_FMT_4),
        ("Current market price",         r.current_market_price,    CCY_FMT_4),
        ("Upside vs market",
                                          r.upside_pct if r.upside_pct is not None else "n/a",
                                          PCT_FMT if r.upside_pct is not None else None),
    ]
    for i, (k, v, fmt) in enumerate(rows, start=5):
        ws.cell(row=i, column=1, value=k).font = BOLD
        c = ws.cell(row=i, column=2, value=v); c.font = THIN
        if fmt: c.number_format = fmt
        if k == "Intrinsic value per share":
            ws.cell(row=i, column=1).fill = TEAL_FILL
            ws.cell(row=i, column=1).font = Font(name="Georgia", size=10,
                                                  bold=True, color="FFFFFFFF")
            c.fill = TEAL_FILL
            c.font = Font(name="Georgia", size=10, bold=True,
                           color="FFFFFFFF")

    row = 18
    for key, label in (("projection", "Dividend projection"),
                        ("breakdown", "PV breakdown"),
                        ("sensitivity", "Sensitivity (Ke x g_terminal)")):
        path = charts.get(key)
        if path and path.exists():
            ws.cell(row=row, column=1, value=label).font = BOLD
            row += 1
            try:
                img = XLImage(BytesIO(path.read_bytes()))
                img.width = 640; img.height = 290
                ws.add_image(img, f"A{row}")
                row += 17
            except Exception as e:
                log.warning("embed failed: %s", e); row += 2
    _autosize(ws, 3)


def _write_stages(wb: Workbook, analysis) -> None:
    ws = wb.create_sheet("Projection")
    headers = ["Year", "Stage", "Growth", "Dividend",
                "Discount factor", "Present value"]
    _set_row(ws, 1, headers, font=SMALL, fill=TEAL_FILL)
    for i, s in enumerate(analysis.result.stages, start=2):
        _set_row(ws, i,
                  [s.year, s.stage, s.growth_rate, s.dividend,
                   s.discount_factor, s.present_value],
                  font=THIN,
                  fmts=[None, None, PCT_FMT, CCY_FMT_4, "0.000000", CCY_FMT_4])
    # Terminal row
    r = analysis.result
    if math.isfinite(r.terminal_value):
        _set_row(ws, len(analysis.result.stages) + 2,
                  ["Terminal", "terminal", r.terminal_growth_rate,
                   r.terminal_value, None, r.pv_terminal_value],
                  font=BOLD, fill=GOLD_FILL,
                  fmts=[None, None, PCT_FMT, CCY_FMT_4, None, CCY_FMT_4])
    _autosize(ws, len(headers))


def _write_sensitivity(wb: Workbook, analysis) -> None:
    ws = wb.create_sheet("Sensitivity")
    sens = analysis.sensitivity or {}
    kes = sens.get("kes") or []
    gts = sens.get("gts") or []
    grid = sens.get("intrinsic") or []
    headers = ["g_term \\ Ke"] + [f"{k*100:.2f}%" for k in kes]
    _set_row(ws, 1, headers, font=SMALL, fill=TEAL_FILL)
    for i, (gt, row_vals) in enumerate(zip(gts, grid), start=2):
        clean = []
        fmts = [None]
        for v in row_vals:
            if v is None or not math.isfinite(v):
                clean.append("inf")
                fmts.append(None)
            else:
                clean.append(v); fmts.append(CCY_FMT_4)
        _set_row(ws, i, [f"{gt*100:.2f}%"] + clean,
                  font=THIN, fmts=fmts)
    _autosize(ws, len(headers))


def _write_commentary(wb: Workbook, analysis) -> None:
    ws = wb.create_sheet("Commentary")
    c = analysis.commentary
    if not c:
        ws.cell(row=1, column=1, value="No commentary drafted.").font = THIN
        return
    ws.merge_cells("A1:C1")
    cc = ws.cell(row=1, column=1, value="DDM ASSUMPTION REVIEW")
    cc.font = H1; cc.fill = TEAL_FILL
    cc.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 28

    ws.merge_cells("A3:C3")
    h = ws.cell(row=3, column=1, value=c.headline)
    h.font = BOLD
    h.alignment = Alignment(wrap_text=True, vertical="top")
    ws.row_dimensions[3].height = 36

    row = 5
    sections = [
        ("HIGH GROWTH",            c.assumption_review.get("high_growth", "")),
        ("TRANSITION",             c.assumption_review.get("transition", "")),
        ("TERMINAL GROWTH",        c.assumption_review.get("terminal_growth", "")),
        ("COST OF EQUITY",         c.assumption_review.get("cost_of_equity", "")),
        ("PAYOUT SUSTAINABILITY",  c.assumption_review.get("payout_sustainability", "")),
        ("VALUATION VIEW",         c.valuation_view),
    ]
    for heading, body in sections:
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=3)
        h2 = ws.cell(row=row, column=1, value=heading)
        h2.font = SMALL; h2.fill = TEAL_FILL
        row += 1
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=3)
        bc = ws.cell(row=row, column=1, value=body)
        bc.font = THIN
        bc.alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[row].height = 44
        row += 2

    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=3)
    h3 = ws.cell(row=row, column=1, value="RISKS TO THESIS")
    h3.font = SMALL; h3.fill = TEAL_FILL
    row += 1
    for risk in c.risks_to_thesis:
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=3)
        ws.cell(row=row, column=1, value=f"  - {risk}").font = THIN
        ws.cell(row=row, column=1).alignment = Alignment(wrap_text=True)
        ws.row_dimensions[row].height = 32
        row += 1
    for col, w in zip("ABC", (30, 30, 30)):
        ws.column_dimensions[col].width = w


def _write_inputs(wb: Workbook, analysis) -> None:
    ws = wb.create_sheet("Inputs")
    _set_row(ws, 1, ["Key", "Value"], font=SMALL, fill=TEAL_FILL)
    d = analysis.inputs.to_dict()
    row = 2
    for k, v in d.items():
        if isinstance(v, (list, dict)):
            v = f"<{type(v).__name__} of {len(v)} items>"
        _set_row(ws, row, [k, v], font=THIN); row += 1
    _autosize(ws, 2)


def write_workbook(analysis, out_dir: Path,
                   charts: dict[str, Path] | None = None) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = _slug(analysis.result.company_name)
    ticker_slug = _slug(analysis.result.ticker or "untickerd")
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M")
    out = out_dir / f"ddm_{slug}_{ticker_slug}_{stamp}.xlsx"
    wb = Workbook()
    _write_summary(wb, analysis, charts or {})
    _write_stages(wb, analysis)
    _write_sensitivity(wb, analysis)
    _write_commentary(wb, analysis)
    _write_inputs(wb, analysis)
    wb.save(out)
    return out
