"""
Excel / PDF export for the Techno Custom Report (frontend: /reports/techno-custom,
under External Reports) — both its modes:

  Standard mode      — page-27-style table (FY-3/FY-2/FY-1/Target/YTD
                        months/CPLY/Cum/Cum-CPLY), filtered to user-picked
                        plants/params. Source: page_techno.generate_major_techno_from_db.
  Custom Period mode — one column per user-defined period (quarter/half/
                        custom range), computed by techno_period.build_period_report.

Visual style mirrors page_production_query_export.py (blue header, light-blue
subheader, zebra rows, `#,##0.000`-style number formatting) for consistency
with the rest of the app; `render_pdf_bytes` is imported from that module
directly rather than duplicated, since it has zero business logic (pure
HTML-string-in, PDF-bytes-out).
"""
import html
import io
import re

import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter

import page_production_query_export as _ppqe

render_pdf_bytes = _ppqe.render_pdf_bytes

_HDR_FILL = PatternFill("solid", fgColor="1A73E8")
_HDR_FONT = Font(bold=True, color="FFFFFF", size=10)
_SUBHDR_FILL = PatternFill("solid", fgColor="E8F0FE")
_SUBHDR_FONT = Font(bold=True, color="174EA6", size=9)
_SECTION_FILL = PatternFill("solid", fgColor="1A73E8")
_SECTION_FONT = Font(bold=True, color="FFFFFF", size=10)
_SAIL_FILL = PatternFill("solid", fgColor="F9AB00")
_SAIL_FONT = Font(bold=True, color="3C2F00", size=9)
_ZEBRA_FILL = PatternFill("solid", fgColor="F8F9FA")
_THIN = Side(style="thin", color="DADCE0")
_BORDER = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)


def _cell_str(v):
    """Standard-mode row values are already pre-formatted strings (from
    page_techno._fmt_param) — pass through, blank for None/empty."""
    if v is None or v == "":
        return ""
    return str(v)


# ── Standard mode ───────────────────────────────────────────────────────────

def filter_major_techno(data: dict, plants=None, params=None) -> dict:
    """Filter generate_major_techno_from_db's raw section/row shape to the
    user-picked plants (plant codes and/or "SAIL") and parameter labels.
    None/falsy = no filtering on that axis."""
    plant_set = set(plants) if plants else None
    param_set = set(params) if params else None
    sections = []
    for sec in data.get("sections", []):
        if param_set is not None and sec.get("label") not in param_set:
            continue
        rows = sec.get("rows", [])
        if plant_set is not None:
            rows = [r for r in rows if r.get("label") in plant_set]
        if not rows:
            continue
        sections.append({**sec, "rows": rows})
    return {**data, "sections": sections}


def build_standard_excel_bytes(data: dict, month: str) -> bytes:
    month_labels = data.get("month_labels") or []
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Techno Custom Report"[:31]

    ws.cell(row=1, column=1, value="Techno Custom Report — Standard (Page 27 style)").font = Font(bold=True, size=13)
    ws.cell(row=2, column=1, value=f"Report month: {month}").font = Font(italic=True, size=9)

    headers = (["Plant", "Unit", f"FY {data.get('fy3_label','')}", f"FY {data.get('fy2_label','')}",
                f"FY {data.get('fy1_label','')}", data.get("target_label", "Target")]
               + month_labels
               + [data.get("cply_label", "CPLY"), data.get("cum_label", "Cum"),
                  data.get("cum_cply_label", "Cum-CPLY")])
    total_cols = len(headers)

    row = 4
    for sec in data.get("sections", []):
        sc = ws.cell(row=row, column=1, value=sec.get("label", ""))
        sc.font = _SECTION_FONT
        sc.fill = _SECTION_FILL
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=total_cols)
        for c in range(2, total_cols + 1):
            ws.cell(row=row, column=c).fill = _SECTION_FILL
        row += 1

        for c, h in enumerate(headers, start=1):
            hc = ws.cell(row=row, column=c, value=h)
            hc.font = _SUBHDR_FONT
            hc.fill = _SUBHDR_FILL
            hc.alignment = Alignment(horizontal="center")
            hc.border = _BORDER
        row += 1

        for idx, r in enumerate(sec.get("rows", [])):
            is_sail = r.get("label") == "SAIL"
            fill = _SAIL_FILL if is_sail else (_ZEBRA_FILL if idx % 2 == 1 else None)
            font = _SAIL_FONT if is_sail else Font(size=9)
            values = ([r.get("label", ""), r.get("unit", ""), r.get("fy3", ""), r.get("fy2", ""),
                       r.get("fy1", ""), r.get("target", "")]
                      + (r.get("months") or [])
                      + [r.get("cply", ""), r.get("cum", ""), r.get("cum_cply", "")])
            for c, v in enumerate(values, start=1):
                vc = ws.cell(row=row, column=c, value=_cell_str(v))
                vc.font = font
                vc.border = _BORDER
                vc.alignment = Alignment(horizontal="left" if c == 1 else "right")
                if fill:
                    vc.fill = fill
            row += 1
        row += 1  # blank spacer row between sections

    ws.column_dimensions["A"].width = 12
    ws.column_dimensions["B"].width = 10
    for i in range(3, total_cols + 1):
        ws.column_dimensions[get_column_letter(i)].width = 9
    ws.freeze_panes = "A5"

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_standard_pdf_html(data: dict, month: str) -> str:
    month_labels = data.get("month_labels") or []
    headers = (["Plant", "Unit", f"FY {data.get('fy3_label','')}", f"FY {data.get('fy2_label','')}",
                f"FY {data.get('fy1_label','')}", data.get("target_label", "Target")]
               + month_labels
               + [data.get("cply_label", "CPLY"), data.get("cum_label", "Cum"),
                  data.get("cum_cply_label", "Cum-CPLY")])
    header_html = "".join(f"<th>{h}</th>" for h in headers)

    sections_html = []
    for sec in data.get("sections", []):
        body_rows = []
        for r in sec.get("rows", []):
            is_sail = r.get("label") == "SAIL"
            values = ([r.get("label", ""), r.get("unit", ""), r.get("fy3", ""), r.get("fy2", ""),
                       r.get("fy1", ""), r.get("target", "")]
                      + (r.get("months") or [])
                      + [r.get("cply", ""), r.get("cum", ""), r.get("cum_cply", "")])
            cells = "".join(
                f'<td class="{"plant" if i == 0 else ""}">{_cell_str(v)}</td>'
                for i, v in enumerate(values))
            body_rows.append(f'<tr class="{"sail-row" if is_sail else ""}">{cells}</tr>')
        sections_html.append(
            f'<div class="section-title">{sec.get("label","")}</div>'
            f'<table><thead><tr>{header_html}</tr></thead>'
            f'<tbody>{"".join(body_rows)}</tbody></table>'
        )

    return f"""<!doctype html>
<html><head><meta charset="utf-8">
<style>
  @page {{ size: A4 landscape; margin: 10mm 8mm; }}
  * {{ box-sizing: border-box; }}
  body {{ font-family: Arial, sans-serif; color: #202124; margin: 0; }}
  h1 {{ font-size: 14pt; margin: 0 0 2px 0; }}
  .subtitle {{ font-size: 9pt; color: #5f6368; margin: 0 0 8px 0; }}
  .section-title {{ background: #1a73e8; color: #fff; font-weight: 700; font-size: 9pt;
    padding: 4px 6px; margin-top: 10px; page-break-after: avoid; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 6.6pt; margin-bottom: 4px; }}
  thead {{ display: table-header-group; }}
  tr {{ page-break-inside: avoid; }}
  th, td {{ border: 1px solid #dadce0; padding: 2px 3px; text-align: right; white-space: nowrap; }}
  th {{ background: #e8f0fe; color: #174ea6; font-weight: 700; }}
  td.plant {{ text-align: left; font-weight: 700; }}
  tr:nth-child(even) td {{ background: #f8f9fa; }}
  tr.sail-row td {{ background: #f9ab00; color: #3c2f00; font-weight: 700; }}
</style>
</head>
<body>
  <h1>Techno Custom Report — Standard (Page 27 style)</h1>
  <p class="subtitle">Report month: {month}</p>
  {''.join(sections_html)}
</body></html>"""


# ── Custom Period mode ──────────────────────────────────────────────────────

def build_period_excel_bytes(data: dict) -> bytes:
    periods = data.get("periods", [])
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Techno Custom Period"[:31]

    ws.cell(row=1, column=1, value="Techno Custom Report — Custom Period").font = Font(bold=True, size=13)
    ws.cell(row=2, column=1, value="Whenever a period runs month-by-month from April (Q1, H1, full FY, Apr–any month) till month cumulative data are shown; others calculated.  * = production-weight data incomplete for this period; simple average shown").font = Font(italic=True, size=9)

    total_cols = 2 + len(periods)
    row = 4
    for sec in data.get("sections", []):
        sc = ws.cell(row=row, column=1, value=f'{sec.get("parameter","")} ({sec.get("unit","")})' if sec.get("unit") else sec.get("parameter", ""))
        sc.font = _SECTION_FONT
        sc.fill = _SECTION_FILL
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=total_cols)
        for c in range(2, total_cols + 1):
            ws.cell(row=row, column=c).fill = _SECTION_FILL
        row += 1

        headers = ["Plant"] + periods
        for c, h in enumerate(headers, start=1):
            hc = ws.cell(row=row, column=c, value=h)
            hc.font = _SUBHDR_FONT
            hc.fill = _SUBHDR_FILL
            hc.alignment = Alignment(horizontal="center")
            hc.border = _BORDER
        row += 1

        for idx, r in enumerate(sec.get("rows", [])):
            is_sail = r.get("plant") == "SAIL"
            fill = _SAIL_FILL if is_sail else (_ZEBRA_FILL if idx % 2 == 1 else None)
            font = _SAIL_FONT if is_sail else Font(size=9)
            pc = ws.cell(row=row, column=1, value=r.get("plant", ""))
            pc.font = font
            pc.border = _BORDER
            if fill:
                pc.fill = fill
            for c, label in enumerate(periods, start=2):
                cell_data = (r.get("values") or {}).get(label) or {}
                disp = cell_data.get("display", "")
                if cell_data.get("method_used") in ("average",) and cell_data.get("warnings"):
                    disp = f"{disp}*" if disp else disp
                vc = ws.cell(row=row, column=c, value=disp)
                vc.font = font
                vc.border = _BORDER
                vc.alignment = Alignment(horizontal="right")
                if fill:
                    vc.fill = fill
            row += 1
        row += 1

    ws.column_dimensions["A"].width = 12
    for i in range(2, total_cols + 1):
        ws.column_dimensions[get_column_letter(i)].width = 14
    ws.freeze_panes = "A5"

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_period_pdf_html(data: dict) -> str:
    periods = data.get("periods", [])
    header_html = "<th>Plant</th>" + "".join(f"<th>{p}</th>" for p in periods)

    sections_html = []
    for sec in data.get("sections", []):
        body_rows = []
        for r in sec.get("rows", []):
            is_sail = r.get("plant") == "SAIL"
            cells = [f'<td class="plant">{r.get("plant","")}</td>']
            for label in periods:
                cell_data = (r.get("values") or {}).get(label) or {}
                disp = cell_data.get("display", "") or "—"
                if cell_data.get("method_used") == "average" and cell_data.get("warnings"):
                    disp = f"{disp}*"
                cells.append(f"<td>{disp}</td>")
            body_rows.append(f'<tr class="{"sail-row" if is_sail else ""}">{"".join(cells)}</tr>')
        title = f'{sec.get("parameter","")} ({sec.get("unit","")})' if sec.get("unit") else sec.get("parameter", "")
        sections_html.append(
            f'<div class="section-title">{title}</div>'
            f'<table><thead><tr>{header_html}</tr></thead>'
            f'<tbody>{"".join(body_rows)}</tbody></table>'
        )

    return f"""<!doctype html>
<html><head><meta charset="utf-8">
<style>
  @page {{ size: A4 landscape; margin: 12mm 10mm; }}
  * {{ box-sizing: border-box; }}
  body {{ font-family: Arial, sans-serif; color: #202124; margin: 0; }}
  h1 {{ font-size: 14pt; margin: 0 0 2px 0; }}
  .subtitle {{ font-size: 9pt; color: #5f6368; margin: 0 0 8px 0; }}
  .section-title {{ background: #1a73e8; color: #fff; font-weight: 700; font-size: 9.5pt;
    padding: 4px 6px; margin-top: 10px; page-break-after: avoid; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 8pt; margin-bottom: 4px; }}
  thead {{ display: table-header-group; }}
  tr {{ page-break-inside: avoid; }}
  th, td {{ border: 1px solid #dadce0; padding: 3px 6px; text-align: right; white-space: nowrap; }}
  th {{ background: #e8f0fe; color: #174ea6; font-weight: 700; }}
  td.plant {{ text-align: left; font-weight: 700; }}
  tr:nth-child(even) td {{ background: #f8f9fa; }}
  tr.sail-row td {{ background: #f9ab00; color: #3c2f00; font-weight: 700; }}
</style>
</head>
<body>
  <h1>Techno Custom Report — Custom Period</h1>
  <p class="subtitle">Whenever a period runs month-by-month from April (Q1, H1, full FY, Apr–any month) till month cumulative data are shown; others calculated. &nbsp; * = production-weight data incomplete for this period; simple average shown</p>
  {''.join(sections_html)}
</body></html>"""


# ── Generic on-screen table (Plant-wise Monthly tab) ───────────────────────
#
# The Plant-wise Monthly tab has four views (single month / period ×
# page-27 major / all DB parameters) whose tables are assembled client-side
# from existing endpoints. Rather than re-deriving each view here, the
# frontend posts exactly the table it shows:
#   {"title", "subtitle", "sheet", "columns": [str, ...], "text_cols": int,
#    "sections": [{"title", "rows": [{"cells": [str, ...], "highlight": bool}]}]}
# The first `text_cols` columns (default 1: the row label) are left-aligned
# text; the rest are right-aligned figures.

_NUM_RE = re.compile(r"^-?[\d,]*\.?\d+$")


def _as_number(s):
    """Display string -> float for Excel ("1,23,456.7" -> 123456.7), else None."""
    t = str(s).strip()
    if not t or not _NUM_RE.match(t):
        return None
    try:
        return float(t.replace(",", ""))
    except ValueError:
        return None


def build_table_excel_bytes(table: dict) -> bytes:
    columns = table.get("columns", [])
    ncols = max(1, len(columns))
    text_cols = table.get("text_cols", 1)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = (table.get("sheet") or "Techno")[:31]

    ws.cell(row=1, column=1, value=table.get("title", "")).font = Font(bold=True, size=13)
    ws.cell(row=2, column=1, value=table.get("subtitle", "")).font = Font(italic=True, size=9)

    header_row = 4
    for c, h in enumerate(columns, start=1):
        hc = ws.cell(row=header_row, column=c, value=h)
        hc.font = _SUBHDR_FONT
        hc.fill = _SUBHDR_FILL
        hc.alignment = Alignment(horizontal="left" if c <= text_cols else "center", wrap_text=True)
        hc.border = _BORDER
    row = header_row + 1

    for sec in table.get("sections", []):
        if sec.get("title"):
            sc = ws.cell(row=row, column=1, value=sec["title"])
            sc.font = _SECTION_FONT
            for c in range(1, ncols + 1):
                ws.cell(row=row, column=c).fill = _SECTION_FILL
            if ncols > 1:
                ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=ncols)
            row += 1
        for idx, r in enumerate(sec.get("rows", [])):
            hl = bool(r.get("highlight"))
            fill = _SAIL_FILL if hl else (_ZEBRA_FILL if idx % 2 == 1 else None)
            font = _SAIL_FONT if hl else Font(size=9)
            for c, v in enumerate(r.get("cells", [])[:ncols], start=1):
                num = _as_number(v) if c > text_cols else None
                if num is not None:
                    cell = ws.cell(row=row, column=c, value=num)
                    decimals = len(str(v).split(".")[1]) if "." in str(v) else 0
                    cell.number_format = "#,##0" + ("." + "0" * decimals if decimals else "")
                else:
                    cell = ws.cell(row=row, column=c, value="" if v in (None, "—") else str(v))
                cell.font = font
                cell.border = _BORDER
                cell.alignment = Alignment(horizontal="left" if c <= text_cols else "right")
                if fill:
                    cell.fill = fill
            row += 1

    ws.column_dimensions["A"].width = 38
    for i in range(2, ncols + 1):
        ws.column_dimensions[get_column_letter(i)].width = 14
    # A coordinate string, not ws.cell(): the first body row is often a
    # merged section title, whose cells are MergedCell objects.
    ws.freeze_panes = f"B{header_row + 1}"

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_table_pdf_html(table: dict) -> str:
    def esc(s):
        return html.escape("" if s is None else str(s))

    columns = table.get("columns", [])
    ncols = max(1, len(columns))
    text_cols = table.get("text_cols", 1)
    header_html = "".join(
        f'<th class="lbl">{esc(h)}</th>' if i < text_cols else f"<th>{esc(h)}</th>"
        for i, h in enumerate(columns))
    body = []
    for sec in table.get("sections", []):
        if sec.get("title"):
            body.append(f'<tr class="sec"><td colspan="{ncols}">{esc(sec["title"])}</td></tr>')
        for idx, r in enumerate(sec.get("rows", [])):
            cls = "hl" if r.get("highlight") else ("z" if idx % 2 == 1 else "")
            cells = []
            for i, v in enumerate(r.get("cells", [])[:ncols]):
                text = esc(v) if v not in (None, "") else "—"
                if i == 0:
                    cells.append(f'<td class="lbl">{text}</td>')
                elif i < text_cols:
                    cells.append(f'<td class="txt">{text}</td>')
                else:
                    cells.append(f"<td>{text}</td>")
            body.append(f'<tr class="{cls}">{"".join(cells)}</tr>')
    orientation = "landscape" if ncols > 6 else "portrait"
    font = "6.8pt" if ncols > 12 else ("8pt" if ncols > 7 else "9pt")
    return f"""<!doctype html>
<html><head><meta charset="utf-8">
<style>
  @page {{ size: A4 {orientation}; margin: 10mm 8mm; }}
  * {{ box-sizing: border-box; }}
  body {{ font-family: Arial, sans-serif; color: #202124; margin: 0; }}
  h1 {{ font-size: 14pt; margin: 0 0 2px 0; }}
  .subtitle {{ font-size: 9pt; color: #5f6368; margin: 0 0 8px 0; }}
  table {{ width: 100%; border-collapse: collapse; font-size: {font}; }}
  thead {{ display: table-header-group; }}
  tr {{ page-break-inside: avoid; }}
  th, td {{ border: 1px solid #dadce0; padding: 2px 5px; text-align: right; white-space: nowrap; }}
  th {{ background: #e8f0fe; color: #174ea6; font-weight: 700; }}
  .lbl {{ text-align: left; }}
  td.lbl {{ font-weight: 600; white-space: normal; }}
  td.txt {{ text-align: left; color: #5f6368; }}
  tr.sec td {{ background: #1a73e8; color: #fff; font-weight: 700; text-align: left; page-break-after: avoid; }}
  tr.z td {{ background: #f8f9fa; }}
  tr.hl td {{ background: #f9ab00; color: #3c2f00; font-weight: 700; }}
</style>
</head>
<body>
  <h1>{esc(table.get("title", ""))}</h1>
  <p class="subtitle">{esc(table.get("subtitle", ""))}</p>
  <table><thead><tr>{header_html}</tr></thead><tbody>{"".join(body)}</tbody></table>
</body></html>"""


# ── Techno Period Analysis (techno_period.build_period_trace) ───────────────

_BASIS_LABEL = {"hm": "Hot Metal", "crude_steel": "Crude Steel", None: "none"}


def build_trace_excel_bytes(data: dict) -> bytes:
    months = data.get("months", [])
    span = f"{months[0]} to {months[-1]} ({len(months)} months)" if months else ""
    wb = openpyxl.Workbook()

    # Summary: plants down, parameters across
    ws = wb.active
    ws.title = "Summary"
    ws.cell(row=1, column=1, value="Techno Period Analysis").font = Font(bold=True, size=13)
    ws.cell(row=2, column=1, value=f"Months: {', '.join(months)}  [{span}]. Computed fresh over the selected months "
                                   "(not page 27's reported till-month).  * = simple average used, weights incomplete").font = Font(italic=True, size=9)
    sections = data.get("sections", [])
    plants = []
    for sec in sections:
        for r in sec.get("rows", []):
            if r["plant"] not in plants:
                plants.append(r["plant"])
    for c, h in enumerate(["Plant"] + [f'{s["parameter"]} ({s["unit"]})' if s.get("unit") else s["parameter"]
                                      for s in sections], start=1):
        hc = ws.cell(row=4, column=c, value=h)
        hc.font, hc.fill, hc.border = _HDR_FONT, _HDR_FILL, _BORDER
        hc.alignment = Alignment(horizontal="center", wrap_text=True)
    for i, plant in enumerate(plants):
        is_sail = plant == "SAIL"
        font = _SAIL_FONT if is_sail else Font(size=9)
        fill = _SAIL_FILL if is_sail else (_ZEBRA_FILL if i % 2 else None)
        row = 5 + i
        cells = [plant]
        for sec in sections:
            r = next((x for x in sec["rows"] if x["plant"] == plant), None)
            disp = (r or {}).get("display", "")
            if disp and (r or {}).get("method_used") == "average" and (r or {}).get("warnings"):
                disp += "*"
            cells.append(disp)
        for c, v in enumerate(cells, start=1):
            cc = ws.cell(row=row, column=c, value=v)
            cc.font, cc.border = font, _BORDER
            cc.alignment = Alignment(horizontal="left" if c == 1 else "right")
            if fill:
                cc.fill = fill
    ws.column_dimensions["A"].width = 12
    for c in range(2, len(sections) + 2):
        ws.column_dimensions[get_column_letter(c)].width = 18
    ws.row_dimensions[4].height = 32
    ws.freeze_panes = "B5"

    # Workings: month-by-month values and weights per parameter / plant
    wk = wb.create_sheet("Workings")
    wk.cell(row=1, column=1, value="Techno Period Analysis - workings").font = Font(bold=True, size=13)
    wk.cell(row=2, column=1, value=span).font = Font(italic=True, size=9)
    row = 4
    for sec in sections:
        title = f'{sec["parameter"]}' + (f' ({sec["unit"]})' if sec.get("unit") else "")
        title += f'  -  method: {sec.get("method")}, weight: {_BASIS_LABEL.get(sec.get("basis"), sec.get("basis"))}'
        sc = wk.cell(row=row, column=1, value=title)
        sc.font, sc.fill = _SECTION_FONT, _SECTION_FILL
        for c in range(2, 6):
            wk.cell(row=row, column=c).fill = _SECTION_FILL
        row += 1
        for r in sec.get("rows", []):
            is_sail = r["plant"] == "SAIL"
            heads = ["Plant" if is_sail else "Month", "Unit / Shop", "Value", "Weight", "Weight share %"]
            wk.cell(row=row, column=1, value=r["plant"]).font = _SAIL_FONT if is_sail else Font(bold=True, size=10)
            row += 1
            for c, h in enumerate(heads, start=1):
                hc = wk.cell(row=row, column=c, value=h)
                hc.font, hc.fill, hc.border = _SUBHDR_FONT, _SUBHDR_FILL, _BORDER
                hc.alignment = Alignment(horizontal="center")
            row += 1
            detail = r.get("detail") or []
            tot_w = sum(d["weight"] for d in detail if d.get("weight"))
            for d in detail:
                w = d.get("weight")
                vals = [d.get("plant") or d.get("month"), d.get("shop") or d.get("unit") or "",
                        d.get("value"), w, (w / tot_w if w and tot_w else None)]
                for c, v in enumerate(vals, start=1):
                    cc = wk.cell(row=row, column=c, value=v)
                    cc.font, cc.border = Font(size=9), _BORDER
                    if c in (3, 4):
                        cc.number_format = "#,##0.000"
                    if c == 5:
                        cc.number_format = "0.0%"
                row += 1
            res = wk.cell(row=row, column=1, value=f'Result ({r.get("method_used")})')
            res.font = Font(bold=True, size=9)
            vc = wk.cell(row=row, column=3, value=r.get("value"))
            vc.font, vc.number_format = Font(bold=True, size=9), "#,##0.000"
            if r.get("warnings"):
                wk.cell(row=row, column=6, value=" ".join(r["warnings"])).font = Font(italic=True, size=9, color="B00020")
            row += 2
        row += 1
    wk.column_dimensions["A"].width = 16
    wk.column_dimensions["B"].width = 14
    for c in "CDE":
        wk.column_dimensions[c].width = 16

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
