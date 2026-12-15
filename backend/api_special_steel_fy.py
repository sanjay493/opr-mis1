"""
Special Steel Order / Despatch, FY grade-wise -- one plant's
special_steel_orders rows for every month of a financial year, exactly as
extracted/stored (no grade clubbing). Rows = quality grades grouped by
product, a sum row after each product and a grand total at the end.
Shown as a tab of /data-entry/special-steel-entry, where an editor can
correct any month's figure inline (written straight back to
special_steel_order). Not part of the monthly PDF.

  GET /api/special-steel-fy-report/plants
  GET /api/special-steel-fy-report?plant=BSP&fy_start=2026&measure=order|despatch   -> JSON
  GET /api/special-steel-fy-report/xlsx?...&decimals=N                              -> .xlsx
  GET /api/special-steel-fy-report/pdf?...&decimals=N                               -> .pdf
  PUT /api/special-steel-fy-report/cell   (editor / admin)
"""
import io
import re
from html import escape
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel

import auth
import dbengine
from colors_loader import load_colors_config
from repo import special_steel as rss

router = APIRouter(prefix="/api/special-steel-fy-report", tags=["special-steel-fy-report"])

MEASURES = {
    "order": ("order_qty", "Order"),
    "despatch": ("actual_despatch", "Despatch"),
}
_MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _fy_months(fy_start: int) -> list:
    return [f"{fy_start}-{m:02d}" for m in range(4, 13)] + [f"{fy_start + 1}-{m:02d}" for m in range(1, 4)]


def _fy_label(fy_start: int) -> str:
    return f"{fy_start}-{(fy_start + 1) % 100:02d}"


def _mon_label(ym: str) -> str:
    return f"{_MON[int(ym[5:7]) - 1]}'{ym[2:4]}"


def _sum(vals):
    xs = [v for v in vals if v is not None]
    return sum(xs) if xs else None


def _check(plant: str, fy_start: int, measure: str) -> str:
    if measure not in MEASURES:
        raise HTTPException(400, "measure must be 'order' or 'despatch'")
    if not 2000 <= fy_start <= 2100:
        raise HTTPException(400, "fy_start must be a year, e.g. 2026")
    plant = (plant or "").strip()
    if not plant:
        raise HTTPException(400, "plant is required")
    return plant


def build_report(plant: str, fy_start: int, measure: str) -> dict:
    field, label = MEASURES[measure]
    months = _fy_months(fy_start)
    conn = dbengine.connect()
    try:
        rows = rss.fy_grade_rows(conn.cursor(), plant, months)
    finally:
        conn.close()

    mi = {m: i for i, m in enumerate(months)}
    grid = {}       # (product, section, grade) -> {"values": [...], "sort": int, "last": month}
    for month, product, section, grade, sort_order, order_qty, despatch in rows:
        key = (product, section or "", grade)
        r = grid.setdefault(key, {"values": [None] * 12, "sort": sort_order or 0, "last": ""})
        r["values"][mi[month]] = order_qty if field == "order_qty" else despatch
        if month >= r["last"]:          # row order follows the latest month's sort_order
            r["last"], r["sort"] = month, sort_order or 0

    by_product = {}
    for (product, section, grade), r in grid.items():
        by_product.setdefault(product, []).append({
            "product": product, "section": section, "quality_grade": grade,
            "sort_order": r["sort"], "values": r["values"], "total": _sum(r["values"]),
        })
    groups = []
    for product, items in by_product.items():
        items.sort(key=lambda x: (x["sort_order"], x["section"], x["quality_grade"]))
        sums = [_sum(x["values"][i] for x in items) for i in range(12)]
        groups.append({"product": product, "rows": items, "sum": sums, "sum_total": _sum(sums),
                       "_key": min(x["sort_order"] for x in items)})
    groups.sort(key=lambda g: (g["_key"], g["product"]))
    for g in groups:
        g.pop("_key")
    grand = [_sum(g["sum"][i] for g in groups) for i in range(12)]
    return {
        "plant": plant, "fy_start": fy_start, "fy_label": _fy_label(fy_start),
        "measure": measure, "measure_label": label, "field": field,
        "months": months, "month_labels": [_mon_label(m) for m in months],
        "has_section": any(r["section"] for g in groups for r in g["rows"]),
        "groups": groups, "grand": grand, "grand_total": _sum(grand),
    }


def _title(d: dict) -> str:
    return f"{d['plant']} — Special Steel {d['measure_label']}, Grade-wise, FY {d['fy_label']}"


# ── JSON ────────────────────────────────────────────────────────────────────

@router.get("/plants")
def plants():
    conn = dbengine.connect()
    try:
        return {"plants": [r[0] for r in rss.order_plant_codes(conn.cursor())]}
    finally:
        conn.close()


@router.get("")
def report(plant: str = Query(...), fy_start: int = Query(...), measure: str = Query("order")):
    plant = _check(plant, fy_start, measure)
    return build_report(plant, fy_start, measure)


class CellUpdate(BaseModel):
    plant: str
    month: str
    product: str
    quality_grade: str
    section: str = ""
    measure: str
    value: Optional[float] = None
    sort_order: int = 0


@router.put("/cell")
def save_cell(body: CellUpdate, user: dict = Depends(auth.require_editor_or_admin)):
    if body.measure not in MEASURES:
        raise HTTPException(400, "measure must be 'order' or 'despatch'")
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", body.month or ""):
        raise HTTPException(400, "month must be YYYY-MM")
    if not body.plant.strip() or not body.product or not body.quality_grade:
        raise HTTPException(400, "plant, product and quality_grade are required")
    rss.set_order_cell(body.month, body.plant.strip(), body.product, body.quality_grade,
                       body.section or "", MEASURES[body.measure][0], body.value, body.sort_order)
    return {"status": "ok"}


# ── Excel ───────────────────────────────────────────────────────────────────

def build_xlsx(d: dict, decimals: int, colors: dict) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    def fill(key, dflt):
        v = colors.get(key, dflt)
        v = dflt if not v or not v.startswith("#") else v
        return PatternFill("solid", fgColor=v.lstrip("#").upper())

    numfmt = "#,##0" + ("." + "0" * decimals if decimals else "")
    thin = Side(style="thin", color="999999")
    box = Border(left=thin, right=thin, top=thin, bottom=thin)
    bold = Font(bold=True)
    head_fill = fill("perf_gr_bg", "#e2e8f0")
    sum_fill = fill("mines_perf_total_bg", "#FEF3C7")
    grand_fill = fill("perf_act_bg", "#C6EFCE")

    wb = Workbook()
    ws = wb.active
    ws.title = f"{d['plant']} {d['measure_label']}"[:31]
    lead = ["Product", "Quality Grade"] + (["Section"] if d["has_section"] else [])
    nlead = len(lead)
    ws.cell(row=1, column=1, value=_title(d)).font = Font(bold=True, size=13)
    ws.cell(row=2, column=1, value="Unit: Tonnes")
    hdr = lead + d["month_labels"] + ["FY Total"]
    for c, h in enumerate(hdr, 1):
        cell = ws.cell(row=4, column=c, value=h)
        cell.font, cell.fill, cell.border = bold, head_fill, box
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    def put(r, lead_vals, vals, total, font=None, rfill=None):
        for c, v in enumerate(lead_vals + list(vals) + [total], 1):
            cell = ws.cell(row=r, column=c, value=v)
            cell.border = box
            if c > nlead:
                cell.number_format = numfmt
            if font:
                cell.font = font
            if rfill:
                cell.fill = rfill

    r = 5
    for g in d["groups"]:
        for x in g["rows"]:
            lv = [x["product"], x["quality_grade"]] + ([x["section"]] if d["has_section"] else [])
            put(r, lv, x["values"], x["total"])
            r += 1
        put(r, [f"{g['product']} Total", ""] + ([""] if d["has_section"] else []),
            g["sum"], g["sum_total"], bold, sum_fill)
        r += 1
    put(r, ["Grand Total", ""] + ([""] if d["has_section"] else []), d["grand"], d["grand_total"],
        bold, grand_fill)

    ws.column_dimensions["A"].width = 22
    ws.column_dimensions["B"].width = 42
    if d["has_section"]:
        ws.column_dimensions["C"].width = 18
    for c in range(nlead + 1, len(hdr) + 1):
        ws.column_dimensions[get_column_letter(c)].width = 11
    ws.freeze_panes = ws.cell(row=5, column=nlead + 1)
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToHeight = 0
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ── PDF ─────────────────────────────────────────────────────────────────────

def _fmt(v, decimals: int) -> str:
    return "" if v is None else f"{v:,.{decimals}f}"


def build_html(d: dict, decimals: int, colors: dict) -> str:
    def c(key, dflt):
        v = colors.get(key, dflt)
        return dflt if not v or v == "transparent" else v

    sec = d["has_section"]
    lead_th = '<th class="l">Quality Grade</th>' + ('<th class="l">Section</th>' if sec else "")
    head = ("<thead><tr>" + lead_th + "".join(f"<th>{escape(m)}</th>" for m in d["month_labels"])
            + '<th class="tot">FY Total</th></tr></thead>')
    ncols = 1 + (1 if sec else 0) + 13

    def nums(vals, total):
        return "".join(f"<td>{_fmt(v, decimals)}</td>" for v in vals) + f'<td class="tot">{_fmt(total, decimals)}</td>'

    body = []
    for g in d["groups"]:
        body.append(f'<tbody><tr class="grp"><td colspan="{ncols}">{escape(g["product"])}</td></tr>')
        for x in g["rows"]:
            lead = f'<td class="l">{escape(x["quality_grade"])}</td>' + (
                f'<td class="l">{escape(x["section"])}</td>' if sec else "")
            body.append(f"<tr>{lead}{nums(x['values'], x['total'])}</tr>")
        span = 2 if sec else 1
        body.append(f'<tr class="sum"><td class="l" colspan="{span}">{escape(g["product"])} Total</td>'
                    f'{nums(g["sum"], g["sum_total"])}</tr></tbody>')
    span = 2 if sec else 1
    body.append(f'<tbody><tr class="grand"><td class="l" colspan="{span}">Grand Total</td>'
                f'{nums(d["grand"], d["grand_total"])}</tr></tbody>')
    if not d["groups"]:
        table = f'<p>No special steel data for {escape(d["plant"])} in FY {escape(d["fy_label"])}.</p>'
    else:
        table = f"<table>{head}{''.join(body)}</table>"

    line, blk = "#9ca3af", "#000"
    css = f"""
  @page {{ size: A4 landscape; margin: 8mm; }}
  body {{ font-family: Arial, sans-serif; margin: 0; }}
  .hd {{ display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 4px; }}
  h2 {{ font-size: 12pt; margin: 0; }}
  .unit {{ font-size: 8.5pt; }}
  table {{ border-collapse: collapse; width: 100%; font-size: 7.6pt; }}
  th, td {{ border: 1px solid {line}; padding: 1.5px 3px; }}
  th {{ background: {c("perf_gr_bg", "#e2e8f0")}; font-weight: 700; text-align: center; border-color: {blk}; }}
  td {{ text-align: right; white-space: nowrap; }}
  td.l, th.l {{ text-align: left; white-space: normal; }}
  .tot {{ font-weight: 700; }}
  tbody {{ break-inside: auto; }}
  tr {{ break-inside: avoid; }}
  tr.grp td {{ font-weight: 700; text-align: left; background: #fff; border-top: 1px solid {blk}; }}
  tr.sum td {{ font-weight: 700; background: {c("mines_perf_total_bg", "#FEF3C7")}; }}
  tr.grand td {{ font-weight: 700; background: {c("perf_act_bg", "#C6EFCE")}; border-top: 1px solid {blk}; border-bottom: 1px solid {blk}; }}
"""
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>{css}</style></head><body>'
            f'<div class="hd"><h2>{escape(_title(d))}</h2><span class="unit">Unit: Tonnes</span></div>'
            f"{table}</body></html>")


def render_pdf(html: str) -> bytes:
    """Synchronous -- call from a plain `def` route (FastAPI threadpool)."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        page.emulate_media(media="print")
        page.set_content(html, wait_until="load")
        pdf = page.pdf(prefer_css_page_size=True, print_background=True)
        browser.close()
    return pdf


def _fname(d: dict, ext: str) -> str:
    return f"SpecialSteel_{d['measure_label']}_{d['plant']}_FY{d['fy_label']}.{ext}"


@router.get("/xlsx")
def report_xlsx(plant: str = Query(...), fy_start: int = Query(...), measure: str = Query("order"),
                decimals: int = Query(0, ge=0, le=3)):
    plant = _check(plant, fy_start, measure)
    d = build_report(plant, fy_start, measure)
    content = build_xlsx(d, decimals, load_colors_config())
    return StreamingResponse(
        io.BytesIO(content),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{_fname(d, "xlsx")}"'},
    )


@router.get("/pdf")
def report_pdf(plant: str = Query(...), fy_start: int = Query(...), measure: str = Query("order"),
               decimals: int = Query(0, ge=0, le=3)):
    plant = _check(plant, fy_start, measure)
    d = build_report(plant, fy_start, measure)
    content = render_pdf(build_html(d, decimals, load_colors_config()))
    return Response(content, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{_fname(d, "pdf")}"'})
