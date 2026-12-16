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
"""
import re

from fastapi import APIRouter, Depends, HTTPException, Query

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
