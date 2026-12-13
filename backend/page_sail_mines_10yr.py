"""
Last page of the report (after Annexure-4's SAIL (8 Plants) Production Trend):
"Iron Ore Performance of SAIL Mines during last ten years", the ten FYs before
the report month's FY, '000 Tonnes. Everything comes from the mines tables via
repo.mines.get_iron_ore_fy_summary (mapping documented there); a figure with no
rows prints as 0, like the source sheet this page was modelled on.
"""
from repo import mines as rm

SAIL_MINES_10YR_PAGE_ID = 1077


def _fy_of(report_month: str) -> int:
    y, m = int(report_month[:4]), int(report_month[5:7])
    return y if m >= 4 else y - 1


def generate_sail_mines_10yr(report_month: str) -> dict:
    fys = list(range(_fy_of(report_month) - 10, _fy_of(report_month)))
    data = rm.get_iron_ore_fy_summary(fys)

    def col(key):
        return [data[fy].get(key) or 0 for fy in fys]

    def plus(a, b):
        return [x + y for x, y in zip(a, b)]

    sales_total = plus(col("sales_fresh"), col("sales_subgrade"))
    dispatch_total = plus(col("rail"), col("road"))
    spec = [
        ("Fresh Production", None, col("fresh_prod"), False),
        ("Gua Dump Fines", None, col("gua_dump_fines"), False),
        ("Dalli Pellet", None, col("dalli_pellet"), False),
        ("Sales dispatched", "Fresh", col("sales_fresh"), False),
        (None, "Sub-grade", col("sales_subgrade"), False),
        (None, "Total", sales_total, True),
        ("Iron Ore Dispatch", "Rail", col("rail"), False),
        (None, "Road", col("road"), False),
        (None, "Total", dispatch_total, True),
    ]
    return {
        "type": "sail_mines_10yr",
        "title": "Iron Ore Performance of SAIL Mines during last ten years",
        "unit": "'000 Tonnes",
        "years": [f"{fy}-{(fy + 1) % 100:02d}" for fy in fys],
        "rows": [{"group": g, "sub": s, "total": t, "values": [f"{round(v):,}" for v in vals]}
                 for g, s, vals, t in spec],
    }
