"""
Plant month data -- every production and techno figure stored for one plant
and one month, as JSON, for transmitting to other systems. Shown as the
"Plant Month Data (API)" tab of /reports/external.

Every route needs a logged-in session or an X-API-Key header holding a key
made on Admin > API Keys.

  GET /api/plant-month-data/plants
  GET /api/plant-month-data?plant=BSP&month=2026-08
    -> {plant, month,
        production: {actual: {item: value}, abp: {...}, mou: {...}},
        techno: {unit: {month: {...}, till_month: {...}}}}
  GET /api/plant-month-data/xlsx?plant=BSP&month=2026-08
    -> the same data as an Excel workbook: a Production sheet (Actual / ABP /
       MoU under one month header) and a Techno sheet where units of one kind
       (BF-1, BF-2, BF_Shop...; all rolling mills) share one block of
       parameter rows, each unit a merged header over Month / Till Month.
"""
import io
import re
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

import auth
from constants import ALL_PLANTS
from repo import production as rprod
from repo import techno as rtech

router = APIRouter(prefix="/api/plant-month-data", tags=["plant-month-data"],
                   dependencies=[Depends(auth.require_user_or_api_key)])


@router.get("/plants")
def plants():
    return {"plants": ALL_PLANTS}


@router.get("")
def plant_month_data(plant: str = Query(...), month: str = Query(...)):
    return _data(plant, month)


def _data(plant: str, month: str) -> dict:
    # Tolerate quotes/spaces picked up when a URL is copied out of a curl example.
    plant = plant.strip(" \"'").upper()
    month = month.strip(" \"'")
    if plant not in ALL_PLANTS:
        raise HTTPException(400, f"plant must be one of {', '.join(ALL_PLANTS)} (got {plant!r})")
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
        raise HTTPException(400, f"month must be YYYY-MM, e.g. 2026-08 (got {month!r})")
    production = {
        measure: {item: v for (_, _, item), v in sorted(rprod.values([month], [plant], None, measure).items())}
        for measure in ("actual", "abp", "mou")
    }
    return {
        "plant": plant,
        "month": month,
        "production": production,
        "techno": rtech.get_techno_data(plant, month),
    }


_PREFIX_NAMES = {"BF": "Blast Furnaces", "SMS": "Steel Melt Shops", "SP": "Sinter Plants",
                 "CO": "Coke Ovens", "COB": "Coke Ovens"}


def _techno_groups(techno: dict) -> list:
    """[(group title, [unit, ...])] in first-seen order. Rolling mills (units
    reporting rolling_rate) form one group; other units group by the name
    leading letters (BF-4, BF_Shop -> BF; SMS, SMS-I -> SMS); a lone unit is its own group."""
    groups = {}
    for unit, blob in techno.items():
        params = set((blob or {}).get("month") or {}) | set((blob or {}).get("till_month") or {})
        if "rolling_rate" in params:
            key = "Mills"
        else:
            prefix = re.match(r"[A-Za-z]*", unit).group(0) or unit  # SMS-II, SMS, CRM 3 -> SMS, SMS, CRM
            key = _PREFIX_NAMES.get(prefix.upper(), prefix)
        groups.setdefault(key, []).append(unit)
    # A prefix that only one unit has (Coal_Consumption) keeps the unit's own name.
    return [(units[0] if len(units) == 1 else key, units) for key, units in groups.items()]


_THIN = Side(style="thin", color="94A3B8")
_BOX = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)
_HEAD = dict(font=Font(bold=True, color="FFFFFF"), fill=PatternFill("solid", fgColor="1E3A5F"),
             alignment=Alignment(horizontal="center", vertical="center", wrap_text=True), border=_BOX)
_TITLE = Font(bold=True, size=12)
_NUM = "#,##0.00"  # display only; the cell keeps the full stored value


def _cell(ws, row, col, value=None, **style):
    c = ws.cell(row=row, column=col, value=value)
    c.border = _BOX
    for k, v in style.items():
        setattr(c, k, v)
    return c


def _head(ws, row, col, value, row2=None, col2=None):
    """Header cell, merged down to row2 / across to col2 when given."""
    _cell(ws, row, col, value, **_HEAD)
    if row2 or col2:
        for r in range(row, (row2 or row) + 1):
            for c in range(col, (col2 or col) + 1):
                _cell(ws, r, c, ws.cell(r, c).value, **_HEAD)
        ws.merge_cells(start_row=row, start_column=col, end_row=row2 or row, end_column=col2 or col)


def build_xlsx(data: dict) -> bytes:
    mon = datetime.strptime(data["month"], "%Y-%m").strftime("%b'%y")
    wb = Workbook()

    ws = wb.active
    ws.title = "Production"
    ws.cell(1, 1, f"{data['plant']} - Production - {mon}").font = _TITLE
    _head(ws, 3, 1, "Item", row2=4)
    _head(ws, 3, 2, mon, col2=4)
    for i, h in enumerate(("Actual", "ABP", "MoU")):
        _head(ws, 4, 2 + i, h)
    prod = data["production"]
    items = sorted({it for m in ("actual", "abp", "mou") for it in prod[m]})
    for r, it in enumerate(items, start=5):
        _cell(ws, r, 1, it)
        for i, m in enumerate(("actual", "abp", "mou")):
            _cell(ws, r, 2 + i, prod[m].get(it), number_format=_NUM)
    ws.column_dimensions["A"].width = 40
    for col in "BCD":
        ws.column_dimensions[col].width = 13
    ws.freeze_panes = "B5"

    ws = wb.create_sheet("Techno")
    ws.cell(1, 1, f"{data['plant']} - Techno-economic parameters - {mon}").font = _TITLE
    ws.column_dimensions["A"].width = 32
    row = 3
    techno = data["techno"]
    for title, units in _techno_groups(techno):
        ws.cell(row, 1, title).font = Font(bold=True, size=11, color="1E3A5F")
        row += 1
        _head(ws, row, 1, "Parameter", row2=row + 1)
        for j, unit in enumerate(units):
            col = 2 + 2 * j
            _head(ws, row, col, unit, col2=col + 1)
            _head(ws, row + 1, col, "Month")
            _head(ws, row + 1, col + 1, "Till Month")
        params = []  # union of the units' parameters, first-seen order
        for unit in units:
            blob = techno[unit] or {}
            for k in [*(blob.get("month") or {}), *(blob.get("till_month") or {})]:
                if k not in params:
                    params.append(k)
        row += 2
        for k in params:
            _cell(ws, row, 1, k)
            for j, unit in enumerate(units):
                blob = techno[unit] or {}
                _cell(ws, row, 2 + 2 * j, (blob.get("month") or {}).get(k), number_format=_NUM)
                _cell(ws, row, 3 + 2 * j, (blob.get("till_month") or {}).get(k), number_format=_NUM)
            row += 1
        row += 1
    for c in range(2, ws.max_column + 1):
        ws.column_dimensions[get_column_letter(c)].width = 11

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


@router.get("/xlsx")
def plant_month_xlsx(plant: str = Query(...), month: str = Query(...)):
    data = _data(plant, month)
    name = f"{data['plant']}_{data['month']}_production_techno.xlsx"
    return Response(build_xlsx(data),
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{name}"',
                             "Access-Control-Expose-Headers": "Content-Disposition"})
