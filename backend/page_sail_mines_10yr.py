"""
Last page of the report (after Annexure-4's SAIL (8 Plants) Production Trend):
"Iron Ore Performance of SAIL Mines during last ten years", FY2016-17 to
FY2025-26, '000 Tonnes.

The figures of _SCAN are the ones on the scanned source sheet (Scanned
Document.pdf) and are kept as provided. A cell of FY2016-17..FY2024-25 is read
from the mines tables (repo.mines.get_iron_ore_fy_summary, mapping documented
there) only where the DB value agrees with the scan, so a wrong DB entry never
changes this page and, once the DB entry is corrected, it is simply picked up.
FY2025-26 is read entirely from the DB. A DB value with no rows counts as 0.
"""
from repo import mines as rm

SAIL_MINES_10YR_PAGE_ID = 1077

_FIRST_FY = 2016
_LAST_FY = 2025   # the column read entirely from the DB

# key -> FY2016-17 .. FY2025-26 as on the scan (FY2025-26 entry unused).
_SCAN = {
    "fresh_prod": [26444, 26834, 28347, 29276, 30063, 34151, 33776, 34339, 33785, 35577],
    "gua_dump_fines": [0, 0, 0, 0, 0, 0, 0, 63, 289, 506],
    "dalli_pellet": [0, 0, 0, 0, 0, 0, 0, 0, 0, 497],
    "sales_fresh": [0, 0, 0, 156, 3036, 1560, 0, 198, 72, 1196],
    "sales_subgrade": [0, 0, 0, 0, 1512, 944, 580, 962, 588, 1296],
    "sales_total": [0, 0, 0, 156, 4548, 2504, 580, 1160, 660, 2492],
    "rail": [25448, 25842, 28013, 29467, 30151, 33840, 33102, 34466, 33969, 36240],
    "road": [0, 0, 0, 0, 1500, 940, 580, 962, 588, 1509],
    "dispatch_total": [25448, 25842, 28013, 29467, 31651, 34780, 33682, 35428, 34557, 37749],
}


def generate_sail_mines_10yr() -> dict:
    fys = list(range(_FIRST_FY, _LAST_FY + 1))
    data = rm.get_iron_ore_fy_summary(fys)

    db = {}
    for fy in fys:
        d = {k: data[fy].get(k) or 0 for k in
             ("fresh_prod", "gua_dump_fines", "dalli_pellet", "sales_fresh", "sales_subgrade", "rail", "road")}
        d["sales_total"] = d["sales_fresh"] + d["sales_subgrade"]
        d["dispatch_total"] = d["rail"] + d["road"]
        db[fy] = d

    def col(key):
        vals = []
        for i, fy in enumerate(fys):
            v = db[fy][key]
            vals.append(v if fy == _LAST_FY or round(v) == _SCAN[key][i] else _SCAN[key][i])
        return vals

    spec = [
        ("Fresh Production", None, "fresh_prod", False),
        ("Gua Dump Fines", None, "gua_dump_fines", False),
        ("Dalli Pellet", None, "dalli_pellet", False),
        ("Sales dispatched", "Fresh", "sales_fresh", False),
        (None, "Sub-grade", "sales_subgrade", False),
        (None, "Total", "sales_total", True),
        ("Iron Ore Dispatch", "Rail", "rail", False),
        (None, "Road", "road", False),
        (None, "Total", "dispatch_total", True),
    ]
    return {
        "type": "sail_mines_10yr",
        "title": "Iron Ore Performance of SAIL Mines during last ten years",
        "unit": "'000 Tonnes",
        "years": [f"{fy}-{(fy + 1) % 100:02d}" for fy in fys],
        "rows": [{"group": g, "sub": s, "total": t, "values": [f"{round(v):,}" for v in col(k)]}
                 for g, s, k, t in spec],
    }
