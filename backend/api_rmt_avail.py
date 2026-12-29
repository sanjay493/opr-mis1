"""
RMT "Saleable Steel production plan and availability" report (rmt_avail.py).

  GET  /api/rmt-avail?month=YYYY-MM        -> the report as JSON (mapped + typed + calculated)
  GET  /api/rmt-avail/form?month=YYYY-MM   -> the same rows, for the entry form
  POST /api/rmt-avail                      -> save the month's typed cells (editor)
  GET  /api/rmt-avail/xlsx?month=YYYY-MM   -> .xlsx laid out as the RMT sheet
  GET  /api/rmt-avail/pdf?month=YYYY-MM    -> .pdf (A4 landscape, one page)

The POST is gated by EditorAdminGateMiddleware via
constants.PAGE_MODULES["rmt_avail"].
"""
import io
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel

import rmt_avail
from api_rmt_plan import _check_month, _clean, _user_email
from colors_loader import load_colors_config
from repo import misc as rmisc

router = APIRouter(prefix="/api/rmt-avail", tags=["rmt-avail"])

HEADERS = ["ITEM", "APP", "Operating\nPlan", "Availabilty for\nHome sales", "Export", "PS+IC", "IPT",
           "Stock avail\nfor Sales", "Remarks"]
VALUE_KEYS = ("app", "op", "avail", "export_qty", "ps_ic", "ipt", "stock")
TYPED_KEYS = ("export_qty", "ps_ic", "stock", "app_typed", "op_typed", "remarks")


class AvailRow(BaseModel):
    row_key: str
    export_qty: Optional[float] = None
    ps_ic: Optional[float] = None
    stock: Optional[float] = None
    app_typed: Optional[float] = None
    op_typed: Optional[float] = None
    remarks: Optional[str] = None


class AvailSaveRequest(BaseModel):
    month: str
    rows: List[AvailRow] = []


@router.get("")
def rmt_avail_json(month: str = Query(...)):
    _check_month(month)
    return rmt_avail.generate(month)


@router.get("/form")
def rmt_avail_form(month: str = Query(...)):
    _check_month(month)
    data = rmt_avail.generate(month)
    typed = rmisc.rmt_avail_manual(month) or {}
    for r in data["rows"]:
        t = typed.get(r["key"]) or {}
        r["typed"] = {k: t.get(k) for k in TYPED_KEYS}
    return data


def _typed_rows(body: AvailSaveRequest) -> list:
    """The body's rows that carry a value, checked against the known row keys."""
    allowed = rmt_avail.form_keys()
    rows = []
    for r in body.rows:
        if r.row_key not in allowed:
            raise HTTPException(400, f"Unknown row {r.row_key}")
        d = {"row_key": r.row_key, "export_qty": r.export_qty, "ps_ic": r.ps_ic, "stock": r.stock,
             "app_typed": r.app_typed, "op_typed": r.op_typed, "remarks": _clean(r.remarks)}
        if any(v is not None for k, v in d.items() if k != "row_key"):
            rows.append(d)
    return rows


@router.post("")
def rmt_avail_save(body: AvailSaveRequest, request: Request):
    _check_month(body.month)
    rows = _typed_rows(body)
    rmisc.save_rmt_avail_manual(body.month, rows, _user_email(request))
    return {"status": "ok", "rows": len(rows)}


@router.post("/preview")
def rmt_avail_preview(body: AvailSaveRequest):
    """The report as it would be with these typed cells, nothing saved (the
    entry form's live Availability / totals)."""
    _check_month(body.month)
    return rmt_avail.generate(body.month, {r["row_key"]: r for r in _typed_rows(body)})


# ── Excel ────────────────────────────────────────────────────────────────────

def _workbook(data: dict) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

    colors = load_colors_config()
    fill = lambda key, dflt: PatternFill("solid", fgColor=colors.get(key, dflt).lstrip("#")[:6])
    hdr_fill = fill("rmt_header_bg", "#E2E8F0")
    app_fill, op_fill = fill("perf_app_bg", "#FFF2CC"), fill("rmt_op_bg", "#DDEBF7")
    thin = Side(style="thin", color="000000")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    bold = Font(bold=True)
    center = Alignment(horizontal="center", vertical="center", wrap_text=True)
    wrap = Alignment(horizontal="left", vertical="center", wrap_text=True)

    wb = Workbook()
    ws = wb.active
    ws.title = data["month"]
    ws.cell(1, 2, data["title"]).font = Font(bold=True, size=14)
    ws.cell(2, 8, data["unit"])
    for c, h in enumerate(HEADERS, start=2):
        cell = ws.cell(3, c, h)
        cell.font, cell.alignment, cell.border, cell.fill = bold, center, border, hdr_fill
    ws.row_dimensions[3].height = 32
    r = 4
    for row in data["rows"]:
        kind = row["kind"]
        ws.cell(r, 2, row["label"])
        if kind != "plant":
            for c, k in enumerate(VALUE_KEYS, start=3):
                if row[k] is not None:
                    ws.cell(r, c, round(row[k], 3)).number_format = "0.0"
        ws.cell(r, 10, (row["remarks"] or "").replace("\r\n", "\n")).alignment = wrap
        for c in range(2, 11):
            cell = ws.cell(r, c)
            cell.border = border
            if kind in ("plant", "subtotal", "group"):
                cell.font = bold
            if kind == "plant":
                cell.fill = hdr_fill
            elif c == 3:
                cell.fill = app_fill
            elif c == 4:
                cell.fill = op_fill
        r += 1
    for col, w in zip("ABCDEFGHIJ", (2, 30, 10, 10, 14, 9, 9, 9, 12, 60)):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "C4"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _fname(month: str, ext: str) -> str:
    return f"RMT_Availability_{month}.{ext}"


@router.get("/xlsx")
def rmt_avail_xlsx(month: str = Query(...)):
    _check_month(month)
    return Response(_workbook(rmt_avail.generate(month)),
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{_fname(month, "xlsx")}"'})


@router.get("/pdf")
def rmt_avail_pdf_download(month: str = Query(...)):
    # A plain def: the DB reads and the synchronous Playwright render run in FastAPI's threadpool.
    import rmt_avail_pdf
    _check_month(month)
    content = rmt_avail_pdf.render_pdf(rmt_avail.generate(month), load_colors_config())
    return Response(content, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{_fname(month, "pdf")}"'})
