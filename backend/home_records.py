"""
Record highlights on the home page, for SAIL and each plant: what the selected
month (or April to that month) did better than every earlier year.

  * Production: Hot Metal, Crude Steel, Finished Steel, Saleable Steel. SAIL is
    the 8 plants, Finished Steel including Conversion (as report pages 3 and 4).
  * Techno: the Major 12 Parameters of page 27, per plant / SMS shop / SAIL, and
    the blast furnace ones per furnace. Which direction is better, and the
    figures themselves, come from page_techno_records.

A month is compared with the same calendar month of earlier years ("Best ever
November"); `ever` marks one that beats every earlier month of any name. The
cumulative is compared with the same April-to-month period of earlier years.
Equalling a record does not count. Figures are compared as the reports print
them, so a difference nobody can see never makes a record.
"""
import dbengine
import page_techno as pt
import page_techno_records as ptr
import report_context
from page_records import ALL8, SAIL5, _sail_conversion
from repo import production as rp
from version_cache import VersionedCache

PRODUCTION_ITEMS = [("Hot Metal", "Hot Metal"), ("Total Crude Steel", "Crude Steel"),
                    ("Finished Steel", "Finished Steel"), ("Saleable Steel", "Saleable Steel")]
GROUPS = ["SAIL"] + ALL8
MIN_EARLIER_YEARS = 2   # fewer than this is too little history to call a record

_cache = VersionedCache(maxsize=24)


def _fy_of(month: str) -> int:
    return int(month[:4]) - (int(month[5:7]) < 4)


def _ytd(month: str) -> list:
    """April .. `month` of its financial year."""
    return [m for m in ptr._fy_months(_fy_of(month)) if m <= month]


def month_record(series: dict, month: str, better: str):
    """The record `month` sets in a {'YYYY-MM': value} series, or None."""
    value = series.get(month)
    earlier = {m: v for m, v in series.items() if m < month}
    same = {m: v for m, v in earlier.items() if m[5:] == month[5:]}
    rec = _beats(value, same, better)
    if rec:
        rec["ever"] = _beats(value, earlier, better) is not None
    return rec


def cum_record(series: dict, month: str, better: str):
    """The record April..`month` sets in a {fy_start: cumulative value} series, or None."""
    fy = _fy_of(month)
    return _beats(series.get(fy), {y: v for y, v in series.items() if y < fy}, better)


def _beats(value, earlier: dict, better: str):
    if value is None or len(earlier) < MIN_EARLIER_YEARS:
        return None
    pick = max if better == "high" else min
    period = pick(earlier, key=earlier.get)
    prev = earlier[period]
    if not (value > prev if better == "high" else value < prev):
        return None
    return {"value": value, "prev": prev,
            "prev_period": ptr._fy_label(period) if isinstance(period, int) else period,
            "years": len(earlier) + 1}


def cumulate(series: dict, month: str) -> dict:
    """{fy_start: sum of April..month}, for the FYs that have every one of those months."""
    out = {}
    for fy in {_fy_of(m) for m in series}:
        months = _ytd(f"{fy + (int(month[5:7]) < 4)}-{month[5:7]}")
        if all(m in series for m in months):
            out[fy] = round(sum(series[m] for m in months), 3)
    return out


def sail_series(by_plant: dict, conversion: dict = None) -> dict:
    """SAIL's monthly total: the 8 plants (plus Conversion), only for months
    where all five integrated plants reported."""
    months = set.intersection(*(set(by_plant.get(p, {})) for p in SAIL5))
    return {m: round(sum(s.get(m, 0.0) for s in by_plant.values())
                     + (conversion or {}).get(m, 0.0), 3) for m in months}


def complete_sail(major: dict, param: str) -> dict:
    """SAIL's monthly series for a page-27 parameter without the months where a
    plant or shop that reports it in that FY has no figure: page 27 then
    averages only the others, which could set a false record."""
    rows = [s for (label, p), s in major.items() if p == param and label != "SAIL"]
    fys = [{_fy_of(m) for m in s} for s in rows]
    return {m: v for m, v in major.get(("SAIL", param), {}).items()
            if all(m in s for s, years in zip(rows, fys) if _fy_of(m) in years)}


def _production(month: str) -> list:
    """(group, label, unit, better, monthly, cumulative) per plant and item."""
    with report_context.ensure():
        conn = dbengine.connect()
        try:
            cur = conn.cursor()
            rows = rp.records_rows(cur, rp.records_scope(ALL8, [i for i, _l in PRODUCTION_ITEMS], month))
            conversion = _sail_conversion(cur, month)
        finally:
            conn.close()
    data: dict = {}
    for item, plant, m, value in rows:
        if value:
            data.setdefault(item, {}).setdefault(plant, {})[m] = round(float(value), 3)
    out = []
    for item, label in PRODUCTION_ITEMS:
        by_plant = data.get(item, {})
        sail = sail_series(by_plant, conversion if item == "Finished Steel" else None)
        for group, series in [("SAIL", sail)] + list(by_plant.items()):
            out.append((group, label, "'000 T", "high", series, cumulate(series, month)))
    return out


def _major_cumulative(month: str, first_fy: int) -> dict:
    """{(row label, param): {fy_start: April..month figure}} as page 27 prints it."""
    wanted = {p for p, _u, _b in ptr.MAJOR_PARAMS}
    out: dict = {}
    for fy in range(first_fy, _fy_of(month) + 1):
        page = pt.generate_major_techno_from_db(f"{fy + (int(month[5:7]) < 4)}-{month[5:7]}")
        for sec in page.get("sections", []):
            if sec.get("label") not in wanted:
                continue
            for row in sec.get("rows", []):
                v = ptr._num(row.get("cum"))
                if v is not None:
                    out.setdefault((row["label"], sec["label"]), {})[fy] = v
    return out


def _techno(month: str) -> list:
    data = ptr._collect()
    if data is None:
        return []
    major = data[0]
    first_fy = min(_fy_of(m) for s in major.values() for m in s)
    major_cum = _major_cumulative(month, first_fy)
    mon = int(month[5:7])
    bf, bf_cum = ptr._bf_values(mon)
    bf_labels = {label for label, *_rest in ptr.BF_PARAMS}

    out = []
    for param, unit, better in ptr.MAJOR_PARAMS:
        for (label, p), series in major.items():
            if p != param:
                continue
            group, _, shop = label.partition(" ")
            cum = major_cum.get((label, param), {})
            if label == "SAIL":
                series = complete_sail(major, param)
                # A cumulative counts only when its closing month is complete too.
                cum = {fy: v for fy, v in cum.items() if f"{fy + (mon < 4)}-{mon:02d}" in series}
            out.append((group, f"{param} ({shop})" if shop else param, unit, better, series, cum))
        if param not in bf_labels:
            continue

        def shown(v):   # furnace figures are raw: round them as page 27 would
            return ptr._num(pt._fmt_param(v, param))

        for plant in ptr.PLANTS:
            furnaces = [u for u in ptr.BF_UNITS if u != "BF_Shop" and bf.get((plant, u, param))]
            if len(furnaces) < 2:
                continue   # one furnace (ISP): the plant row already is that furnace
            for u in furnaces:
                out.append((plant, f"{param} — {u}", unit, better,
                            {m: shown(v) for m, v in bf[(plant, u, param)].items() if shown(v)},
                            {int(fy[:4]): shown(v)
                             for fy, v in bf_cum.get((plant, u, param), {}).items() if shown(v)}))
    return out


def generate_home_records(month: str) -> dict:
    return _cache.get_or_compute((month,), None, lambda: _build(month))


def _build(month: str) -> dict:
    groups = {g: {"month": [], "cum": []} for g in GROUPS}
    for area, rows in (("production", _production(month)), ("techno", _techno(month))):
        for group, label, unit, better, monthly, cum in rows:
            for basis, rec in (("month", month_record(monthly, month, better)),
                               ("cum", cum_record(cum, month, better))):
                if rec and group in groups:
                    groups[group][basis].append(
                        {"area": area, "label": label, "unit": unit, "better": better, **rec})
    return {"month": month, "groups": [{"plant": g, **groups[g]} for g in GROUPS]}
