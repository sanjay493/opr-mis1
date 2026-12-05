"""
Special Steel Plants Physical Performance (ASP / SSP / VISP) — a genuine
A4-landscape report page (spliced in by pdf.py's _LANDSCAPE_TYPES handling),
based on Report_format/Special Steel Production history comprehensive.pdf.

Per plant, one row per series:
  ASP  : Crude Steel, Saleable Steel
  SSP  : Crude Steel, Saleable Steel, Stainless Steel, Carbon steel
  VISP : Saleable Steel

Columns: Capacity · Best Achieved (Actual + FY) · FY actuals 16-17 →
(prev-FY − 1) · prev FY actual (annual) · cur-FY ABP (annual plan) ·
cur-FY YTD block Apr-<report month> (APP · Actual · %FF · CPLY · %Growth).
Years are shown yy-yy.

Data sources:
  - Capacity: operating capacity (item_capacity, /data-entry/annual-capacity)
    for Crude / Saleable, else special_steel_phys_meta.
  - Notes / IPT list: the editable tables special_steel_phys_meta
    / _note / special_steel_ipt_requirement (seeded by
    scripts/backfill_special_steel_physical.py, maintained via
    /data-entry/special-steel-physical and /data-entry/special-steel-ipt).
  - History FY actuals + Best-Achieved (Crude Steel / Saleable Steel, all
    plants): production_table FY-sums (Apr–Mar) when a full 12 months are
    present, else the stored special_steel_phys_perf / _meta seed. Carbon /
    Stainless history + best stay on the seed (Carbon Steel Production only
    exists from Apr-2022). Best-Achieved treats the seed value/year as a
    floor — production_table only raises it when a complete FY tops it.
  - cur-FY ABP (annual plan), prev-FY annual actual, and the cur-FY YTD block
    (Actual / CPLY / APP): production_plan_table / production_table, summed
    over the relevant months (plant VISP <- VISL). SSP "Stainless Steel" has
    no item of its own — it is Saleable Steel − Carbon Steel Production (per
    direct instruction), used only when both components have data for the
    period. The cur-FY ABP and the prev-FY annual actual both require a full
    12 months in the source table; otherwise the stored special_steel_phys_
    perf figure stands. (Carbon Steel Production's monthly ABP is entered via
    /data-entry/production, plant SSP.)
Stored figures are '000 T; this page displays Tonnes (× 1000).
"""
from repo import special_steel as rss
from repo import text as rtx
import dbengine
import month_utils
import hardcoded_loader
from repo import production as rp
from repo import ipt as ript
from repo.capacity import get_effective_capacity
import re

HISTORY_START_FY_YEAR = 2016  # first history column (16-17); 14-15/15-16 dropped — overflowed the PDF table

_PLANT_ORDER = ["ASP", "SSP", "VISP"]
_SERIES_LABEL = {
    "CRUDE": "Crude Steel", "SALEABLE": "Saleable Steel",
    "STAINLESS": "Stainless Steel", "CARBON": "Carbon steel",
}
# plant code used in production_table / production_plan_table
_PLANT_DB = {"ASP": "ASP", "SSP": "SSP", "VISP": "VISL"}
# production_table item_name for each series (Stainless has no clean item)
# item_capacity item for each series; Stainless / Carbon have none, so they keep
# the special_steel_phys_meta figure
_CAPACITY_ITEM = {"CRUDE": "Total Crude Steel", "SALEABLE": "Saleable Steel"}
_SERIES_ITEM = {
    "CRUDE": "Total Crude Steel", "SALEABLE": "Saleable Steel",
    "CARBON": "Carbon Steel Production",
}

# cur-FY YTD Actual overrides (Tonnes) — hand-maintained in
# hardcoded_config.json ("special_steel_physical" -> "ytd_actual_override",
# plant -> series -> value). A stopgap per direct instruction (2026-08-27,
# "will map later"): SSP Stainless / Carbon for Apr-Jul'26. Wins over the
# derived / production_table figure; %FF stays blank (no APP) and %Gr is
# recomputed against CPLY. Remove an entry there once a real source is wired.

_MON = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
        "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _fy_label(start_year: int) -> str:
    """Full FY key, e.g. 2023 -> '2023-24' — the format stored in
    special_steel_phys_perf.financial_year."""
    return f"{start_year}-{(start_year + 1) % 100:02d}"


def _yy(fy_label: str) -> str:
    """Display form: '2023-24' -> '23-24'."""
    return fy_label[2:] if fy_label and len(fy_label) == 7 else (fy_label or "")


def _fy_start_year(fy_label: str) -> int:
    return int(fy_label[:4])


def _fy_months(start_year: int) -> list:
    return ([f"{start_year}-{m:02d}" for m in range(4, 13)]
            + [f"{start_year + 1}-{m:02d}" for m in range(1, 4)])


def _t(v_kt):
    """'000 T -> Tonnes."""
    return None if v_kt is None else v_kt * 1000.0


def _fmt(v):
    return "" if v is None else f"{v:,.0f}"


def _pct(a, b):
    if a is None or not b:
        return ""
    return f"{(a / b * 100):.0f}"


def _growth(cur, prev):
    if cur is None or prev is None or prev == 0:
        return ""
    return f"{((cur - prev) / abs(prev) * 100):.0f}"


def _prod_sum(cur, table: str, months: list) -> dict:
    """{(plant_db, item): (sum(month_actual), n_months_present)} over `months`,
    restricted to the special-steel plants + series items.
    table: repo.production measure ('actual' | 'abp')."""
    if not months:
        return {}
    plants = list(_PLANT_DB.values())
    items = list(_SERIES_ITEM.values())
    return {(p, i): (v, n) for p, i, v, n in rp.plant_item_sum_counts(cur, table, plants, items, months)}


def _prod_fy_sums(cur, table: str, from_fy_start: int) -> dict:
    """{(plant_db, item, fy_start): (sum(month_actual), n_months_present)} for
    every financial year (Apr–Mar) from `from_fy_start` onward, restricted to
    the special-steel plants + series items. One query, bucketed by FY in
    Python — feeds the History columns and the Best-Achieved all-time max.
    table: repo.production measure ('actual' | 'abp')."""
    plants = list(_PLANT_DB.values())
    items = list(_SERIES_ITEM.values())
    agg = {}  # (plant, item, fy_start) -> [sum, {months}]
    for rm, p, item, val in rp.plant_item_rows_from(cur, table, plants, items, f"{from_fy_start}-04"):
        y, mo = int(rm[:4]), int(rm[5:7])
        fy_start = y if mo >= 4 else y - 1
        if fy_start < from_fy_start:
            continue
        e = agg.setdefault((p, item, fy_start), [0.0, set()])
        e[0] += val
        e[1].add(rm)
    return {k: (v[0], len(v[1])) for k, v in agg.items()}


def _ipt_tokens(item: str) -> frozenset:
    """'CC Blooms' -> {'cc', 'bloom'}: lower-case words, plural 's' dropped."""
    return frozenset(w[:-1] if len(w) > 3 and w.endswith("s") else w
                     for w in re.findall(r"[a-z0-9]+", (item or "").lower()))


def _ipt_same_item(a: str, b: str) -> bool:
    """Requirement item vs ipt_monthly item on the same route: one word set
    holds the other ('CC Bloom' ~ 'CC Blooms', 'Spade / Jackal / SAILRATH/2PI
    Slabs' ~ 'Spade/ 2Pi / Jackal Slabs')."""
    ta, tb = _ipt_tokens(a), _ipt_tokens(b)
    return bool(ta and tb) and (ta <= tb or tb <= ta)


# From Oct'26 the plant files report the ASP -> RSP Spade/Jackal/2Pi slabs as
# plain "CC Slabs": (from, to, word in the requirement item) -> extra ipt_monthly items.
_IPT_ROUTE_ALIASES = {
    ("ASP", "RSP", "spade"): {"CC Slabs"},
}


def _ipt_row_matches(req_item, frm, to, item) -> bool:
    """ipt_monthly `item` on route frm -> to belongs to requirement row `req_item`."""
    if _ipt_same_item(req_item, item):
        return True
    return any(item in extra for (f, t, word), extra in _IPT_ROUTE_ALIASES.items()
               if (f, t) == (frm, to) and word in _ipt_tokens(req_item))


def ipt_actual_grid(fy: str) -> dict:
    """The FY's IPT requirement rows with monthly actuals ('000 T).
    Per row and month: `auto` = ipt_monthly actual (T) of matching items on
    the same route, / 1000; `manual` = special_steel_ipt_actual entry;
    `value` = manual if entered, else auto. Feeds the PDF table and the
    /data-entry special-steel-ipt-actual form."""
    months = _fy_months(_fy_start_year(fy))
    req = rss.get_ss_ipt_requirement(fy)
    manual = rss.get_ss_ipt_actuals(months)
    conn = dbengine.connect()
    try:
        ipt = ript.plan_actual_rows(conn.cursor(), months)
    finally:
        conn.close()
    rows = []
    for r in req:
        key = (r["item"], r["from_plant"], r["to_plant"])
        auto = {}
        for item, frm, to, m, _plan, act in ipt:
            if act is not None and (frm, to) == key[1:] and _ipt_row_matches(r["item"], frm, to, item):
                auto[m] = auto.get(m, 0.0) + act / 1000.0
        cells = {}
        for m in months:
            man = manual.get(key + (m,))
            a = auto.get(m)
            cells[m] = {"auto": a, "manual": man, "value": man if man is not None else a}
        rows.append({**r, "months": cells})
    return {"fy": fy, "months": months, "rows": rows}


def _kt(v):
    return "" if v is None else f"{v:,.1f}"


def _ipt_item_rowspans(rows):
    """In place: first row of a run sharing `item` gets item_rowspan = run
    length, the rest get 0 (cell merged into the first)."""
    i, n = 0, len(rows)
    while i < n:
        j = i
        while j + 1 < n and rows[j + 1]["item"] == rows[i]["item"]:
            j += 1
        rows[i]["item_rowspan"] = j - i + 1
        for k in range(i + 1, j + 1):
            rows[k]["item_rowspan"] = 0
        i = j + 1


def generate_special_steel_physical(report_month: str) -> dict:
    cur_fy = month_utils.get_fy_for_month(report_month)
    cur_start = _fy_start_year(cur_fy)
    prev_start = cur_start - 1
    history_starts = list(range(HISTORY_START_FY_YEAR, prev_start))
    history_fys = [_fy_label(y) for y in history_starts]        # full keys
    history_fys_disp = [_yy(fy) for fy in history_fys]          # yy-yy display

    ytd_months = month_utils.get_ytd_months(report_month)
    cply_months = [month_utils.get_cply_month(m) for m in ytd_months]
    ytd_label = f"{_MON[int(ytd_months[0][5:7])]}-{_MON[int(report_month[5:7])]}'{cur_start % 100:02d}"

    meta, perf = rss.get_ss_phys_perf()
    ytd_actual_override = hardcoded_loader.section("special_steel_physical")["ytd_actual_override"]

    conn = dbengine.connect()
    cur = conn.cursor()
    try:
        db_fy = _prod_fy_sums(cur, "actual", 2000)
        db_cur_fy_app = _prod_sum(cur, "abp", _fy_months(cur_start))
        db_ytd_act = _prod_sum(cur, "actual", ytd_months)
        db_ytd_cply = _prod_sum(cur, "actual", cply_months)
        db_ytd_app = _prod_sum(cur, "abp", ytd_months)
    finally:
        conn.close()

    def _db_fy(plant, series, fy_start, min_months=12):
        """production_table FY-sum in T for one (plant, series, financial
        year), or None when the item is absent or fewer than `min_months`
        months are present. Stainless = Saleable − Carbon (both must
        resolve) — same rule as _db()."""
        if series == "STAINLESS":
            sal = _db_fy(plant, "SALEABLE", fy_start, min_months)
            carbon = _db_fy(plant, "CARBON", fy_start, min_months)
            return None if sal is None or carbon is None else sal - carbon
        item = _SERIES_ITEM.get(series)
        if item is None:
            return None
        cell = db_fy.get((_PLANT_DB[plant], item, fy_start))
        if cell is None or cell[1] < min_months:
            return None
        return _t(cell[0])

    def _db(store, plant, series, min_months=1):
        """DB value in T, or None when the series has no production_table item
        or fewer than `min_months` months are present (used to require a
        complete 12-month set for the prev-FY annual actual).

        SSP "Stainless Steel" has no production_table item of its own — it is
        derived as Saleable Steel − Carbon Steel Production (per direct
        instruction), and only when BOTH components clear `min_months`."""
        if series == "STAINLESS":
            sal = _db(store, plant, "SALEABLE", min_months)
            carbon = _db(store, plant, "CARBON", min_months)
            return None if sal is None or carbon is None else sal - carbon
        item = _SERIES_ITEM.get(series)
        if item is None:
            return None
        cell = store.get((_PLANT_DB[plant], item))
        if cell is None or cell[1] < min_months:
            return None
        return _t(cell[0])  # '000 T -> T

    sections = []
    for plant in _PLANT_ORDER:
        series_here = sorted(
            (s for (p, s) in meta if p == plant),
            key=lambda s: meta[(plant, s)]["sort_order"],
        )
        rows = []
        for series in series_here:
            m = meta[(plant, series)]
            # Capacity: operating capacity from /data-entry/annual-capacity at
            # the report month, else the stored meta figure.
            capacity_kt = None
            if series in _CAPACITY_ITEM:
                capacity_kt = get_effective_capacity(_PLANT_DB[plant], _CAPACITY_ITEM[series], report_month)
            if capacity_kt is None:
                capacity_kt = m["capacity_kt"]

            def seed_actual(fy_label):
                return _t(perf.get((fy_label, plant, series, "actual")))

            def hist_val(fy_label):
                """History-column actual: production_table FY-sum when a full
                12 months are present, else the stored seed figure."""
                v = _db_fy(plant, series, _fy_start_year(fy_label))
                return v if v is not None else seed_actual(fy_label)

            # prev-FY annual actual: DB FY-sum when a full 12 months are
            # present, else the stored (seed / manually maintained) figure.
            prev_actual = _db_fy(plant, series, prev_start)
            if prev_actual is None:
                prev_actual = seed_actual(_fy_label(prev_start))

            # Best Achieved: the seed value/year is a floor — production_table
            # only raises it when a complete FY tops it (Crude / Saleable
            # only; Carbon Steel Production has no pre-2022 record).
            best_t = _t(m["best_actual_kt"])
            best_yr = m["best_year"]
            if series in ("CRUDE", "SALEABLE"):
                for fy_start in range(2000, cur_start):
                    v = _db_fy(plant, series, fy_start)
                    if v is not None and (best_t is None or v > best_t):
                        best_t, best_yr = v, _fy_label(fy_start)

            ytd_actual = ytd_actual_override.get(plant, {}).get(series)
            if ytd_actual is None:
                ytd_actual = _db(db_ytd_act, plant, series)
            ytd_cply = _db(db_ytd_cply, plant, series)
            ytd_app = _db(db_ytd_app, plant, series)

            # cur-FY ABP: the summed monthly ABP breakdown in
            # production_plan_table when a full 12 months are present (so the
            # figure tracks /data-entry/production edits and Stainless =
            # Saleable − Carbon holds), else the stored figure.
            cur_abp = _db(db_cur_fy_app, plant, series, min_months=12)
            if cur_abp is None:
                cur_abp = _t(perf.get((cur_fy, plant, series, "plan")))

            rows.append({
                "series_label": _SERIES_LABEL.get(series, series),
                "capacity": _fmt(_t(capacity_kt)),
                "best_actual": _fmt(best_t),
                "best_year": _yy(best_yr),
                "history": {_yy(fy): _fmt(hist_val(fy)) for fy in history_fys},
                "prev_actual": _fmt(prev_actual),
                "cur_abp": _fmt(cur_abp),
                "ytd_app": _fmt(ytd_app),
                "ytd_actual": _fmt(ytd_actual),
                "ytd_pct_ful": _pct(ytd_actual, ytd_app),
                "ytd_cply": _fmt(ytd_cply),
                "ytd_growth": _growth(ytd_actual, ytd_cply),
            })
        if rows:
            sections.append({"plant": plant, "rows": rows})

    notes = [t for _so, t in rtx.get_ss_phys_notes(cur_fy)]

    # Monthly actual columns Apr..Mar (blank after the report month) + cumulative Apr..report month.
    grid = ipt_actual_grid(cur_fy)
    ipt_months = [m for m in grid["months"] if m <= report_month]
    ipt_rows = []
    for r in grid["rows"]:
        vals = [r["months"][m]["value"] for m in ipt_months]
        known = [v for v in vals if v is not None]
        ipt_rows.append({
            "item": r["item"], "from": r["from_plant"], "to": r["to_plant"],
            "plan": ("" if r["plan_kt"] is None else f"{r['plan_kt']:g}"),
            "months": [_kt(r["months"][m]["value"]) if m <= report_month else "" for m in grid["months"]],
            "cum": _kt(sum(known)) if known else "",
        })
    _ipt_item_rowspans(ipt_rows)

    return {
        "type": "special_steel_physical",
        "title": "Special Steel Plants Physical Performance",
        "unit": "Tonnes",
        "cur_fy": _yy(cur_fy),
        "prev_fy": _yy(_fy_label(prev_start)),
        "ytd_label": ytd_label,
        "history_fys": history_fys_disp,
        "sections": sections,
        "notes": notes,
        "ipt_title": f"Special Steel Plants IPT requirement {cur_fy}",
        "ipt_rows": ipt_rows,
        "ipt_month_labels": [f"{_MON[int(m[5:7])]}'{m[2:4]}" for m in grid["months"]],
        "ipt_cum_label": f"Cum. {ytd_label}",
    }
