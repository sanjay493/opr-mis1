"""
Page 5 & 6 – Plant-Wise Production Performance.
Page 5: SAIL + BSP + DSP + RSP
Page 6: BSL + ISP + ASP + SSP + VISP
"""
import json as _json

import dbengine
import month_utils
import report_context
from repo import production as rp
from repo import techno as rt

# ---------------------------------------------------------------------------
# Plant / item structure
# Each item: (display_label, db_spec, is_bold, is_nos_day)
#
# db_spec may be:
#   str           – single DB item for the plant
#   list[str]     – sum of multiple DB items for the same plant
#   None          – not in DB; always blank
#   ("AGG", item, [plants]) – aggregate item across multiple plants
#   ("AGG_NOS", item, [plants]) – weighted-average aggregate for nos/day
# ---------------------------------------------------------------------------

from constants import FIVE_PLANTS as _5P, FIVE_PLANTS_VISL as _5PV, ALL_PLANTS as _ALL

# Saleable Steel Despatch: actual from the plant's own despatch item, Plan
# (FY / month / cumulative) = its Saleable Steel plan — per instruction there
# is no separate despatch plan, so %Ful reads despatch against that plan.
_DESPATCH = ("PLAN_OF", "Saleable Steel Despatch", "Saleable Steel")

PAGE5_PLANTS = [
    ("SAIL", [
        ("Oven Pushing (nos/day)", ("AGG_NOS", "Oven Pushing (nos/day)", _5P),  False, True),
        ("Sinter",              ("AGG",     "Total Sinter",         _5P),  False, False),
        ("Hot Metal",           ("AGG",     "Hot Metal",            _5PV), True,  False),
        # Ingot route: DSP ("Bottom Pouring Ingot"), RSP/BSL ("SMS-1 Ingot" —
        # see page17_concast.py's own RSP/BSL Concast-as-difference derivation,
        # same item), and ASP ("Ingot Steel") — the other plants cast
        # everything via Concast.
        ("Ingot",               ("AGG",     {"DSP": "Bottom Pouring Ingot", "RSP": "SMS-1 Ingot",
                                              "BSL": "SMS-1 Ingot", "ASP": "Ingot Steel"},
                                             _5P + ["ASP"]),               False, False),
        # Concast is derived as Crude Steel(Tot) - Ingot rather than summed
        # per-plant: Total Crude Steel = Ingot + Concast, and Crude Steel(Tot)
        # is the authoritative, directly-tracked figure.
        ("Concast",             ("AGG_DIFF",
                                     ("AGG", "Total Crude Steel", _ALL),
                                     ("AGG", {"DSP": "Bottom Pouring Ingot", "RSP": "SMS-1 Ingot",
                                               "BSL": "SMS-1 Ingot", "ASP": "Ingot Steel"}, _5P + ["ASP"]),
                                 ),                                        False, False),
        ("Crude Steel(Tot)",    ("AGG",     "Total Crude Steel",    _ALL), True,  False),
        ("Saleable Steel",      ("AGG",     "Saleable Steel",       _ALL), True,  False),
        # SAIL Finished Steel includes the SAIL-level "Conversion" figure (the
        # same rule as Page 3's "Finished Steel*"); Conversion also gets its own
        # row after the VISL block on page 6.
        ("Finished Steel (incl. Conv.)", ("AGG", {**{p: "Finished Steel" for p in _ALL}, "SAIL": "Conversion"},
                                          _ALL + ["SAIL"]),                True,  False),
        # Five main plants' own "Saleable Semis" item, plus ASP's semi-finished
        # steel (which ASP doesn't track directly — derived as Saleable - Finished).
        ("Semi-finished steel", ("AGG",     {
                                     "BSP": "Saleable Semis",
                                     "DSP": "Saleable Semis",
                                     "RSP": "Saleable Semis",
                                     "BSL": "Saleable Semis",
                                     "ISP": "Saleable Semis",
                                     "ASP": ("SUB", "Saleable Steel", "Finished Steel"),
                                 }, _5P + ["ASP"]),                        False, False),
        ("HR Coils rolling(Tot)", ("AGG",     ["HSM-2 Total HR Coil","HSM Total HR Coil"], _ALL), False, False),
        ("Pig Iron",            ("AGG",     "Pig Iron",             _5PV), False, False),
        # Plan = Saleable Steel plan (no separate despatch plan), per instruction.
        ("Saleable Steel Despatch", ("PLAN_OF", ("AGG", "Saleable Steel Despatch", _ALL),
                                     ("AGG", "Saleable Steel", _ALL)), False, False),
    ]),
    ("BSP", [
        ("Oven Pushing (nos/day)", "Oven Pushing (nos/day)",   False, True),
        ("Sinter Plant-II",     "SP-2",                  False, False),
        ("Sinter plant-III",    "SP-3",                  False, False),
        ("Sinter (Tot)",        "Total Sinter",          True,  False),
        ("Hot Metal",           "Hot Metal",             True,  False),
        ("SMS-2/Concast",       "SMS-2",                 False, False),
        ("SMS-3/Concast",       "SMS-3",                 False, False),
        ("Crude Steel(Tot)",    "Total Crude Steel",     True,  False),
        ("Saleable Steel",      "Saleable Steel",        True,  False),
        ("Finished Steel",      "Finished Steel",        False, False),
        ("Semi-finished steel", "Saleable Semis",        False, False),
        ("Pig Iron",            "Pig Iron",              False, False),
        ("Saleable Steel Despatch", _DESPATCH, False, False),
    ]),
    ("DSP", [
        ("Oven Pushing (nos/day)", "Oven Pushing (nos/day)",   False, True),
        ("SP-I",                "SP-1",                  False, False),
        ("SP-II",               "SP-2",                  False, False),
        ("Sinter (Tot)",        "Total Sinter",          True,  False),
        ("Hot Metal",           "Hot Metal",             True,  False),
        ("Ingot",               "Bottom Pouring Ingot",  False, False),
        ("Concast",             "SMS Total Caster",      False, False),
        ("Crude Steel(Tot)",    "Total Crude Steel",     True,  False),
        ("Saleable Steel",      "Saleable Steel",        True,  False),
        ("Finished Steel",      "Finished Steel",        False, False),
        ("Semi-finished steel", "Saleable Semis",        False, False),
        ("Pig Iron",            "Pig Iron",              False, False),
        ("Saleable Steel Despatch", _DESPATCH, False, False),
    ]),
    ("RSP", [
        ("Oven Pushing (nos/day)", "Oven Pushing (nos/day)",   False, True),
        ("SP-I",                "SP-1",                  False, False),
        ("SP-II",               "SP-2",                  False, False),
        ("SP-III",              "SP-3",                  False, False),
        ("Sinter (Tot)",        "Total Sinter",          True,  False),
        ("Hot Metal",           "Hot Metal",             True,  False),
        ("SMS-1 CCM(CC Slab)",       "SMS-1 CCM-1",           False, False),
        ("SMS-2 CCM-1&2(CC Slab)",   "SMS-2 CCM-1&2",         False, False),
        ("SMS-2 CCM-3(CC Slab)",     "SMS-2 CCM-3",           False, False),
        ("SMS-2 CCM-4(CC Slab)",     "SMS-2 CCM-4",           False, False),
        ("Concast (Tot)",       ["SMS-1 CCM-1", "SMS-2 CCM-1&2", "SMS-2 CCM-3", "SMS-2 CCM-4"], False, False),
        ("Crude Steel(Tot)",    "Total Crude Steel",     True,  False),
        ("Saleable Steel",      "Saleable Steel",        True,  False),
        ("Finished Steel",      "Finished Steel",        False, False),
        ("Semi-finished steel", None,                    False, False),
        ("HR Coils Rolling(Tot)", "HSM-2 Total HR Coil", False, False),
        ("Pig Iron",            "Pig Iron",              False, False),
        ("Saleable Steel Despatch", _DESPATCH, False, False),
    ]),
]

PAGE6_PLANTS = [
    ("BSL", [
        ("Oven Pushing (nos/day)", "Oven Pushing (nos/day)",   False, True),
        ("Sinter",              "Total Sinter",          False, False),
        ("Hot Metal",           "Hot Metal",             True,  False),
        ("SMS-1(CC slab)",      "SMS-1 CCM-1",           False, False),
        ("SMS-2 (CC Slab)",     "SMS-2 CCM-1&2",         False, False),
        ("Crude Steel (Tot)",   "Total Crude Steel",     True,  False),
        ("Saleable Steel",      "Saleable Steel",        True,  False),
        ("Finished Steel",      "Finished Steel",        False, False),
        ("Semi-finished steel", "Saleable Semis",        False, False),
        ("HSM rolling",         "HSM Total HR Coil",     False, False),
        ("Pig Iron",            "Pig Iron",              False, False),
        ("Saleable Steel Despatch", _DESPATCH, False, False),
    ]),
    ("ISP", [
        ("Oven Pushing (nos/day)", "Oven Pushing (nos/day)",   False, True),
        ("Sinter",              "Total Sinter",          False, False),
        ("Hot Metal",           "Hot Metal",             True,  False),
        ("Crude Steel (Total)", "Total Crude Steel",     True,  False),
        ("Saleable Steel",      "Saleable Steel",        True,  False),
        ("Finished Steel",      "Finished Steel",        False, False),
        ("Semi-finished steel", "Saleable Semis",        False, False),
        ("Pig Iron",            "Pig Iron",              False, False),
        ("Saleable Steel Despatch", _DESPATCH, False, False),
    ]),
    ("ASP", [
        ("Ingot steel",         "Ingot Steel",           False, False),
        ("Concast (total)",     "Total Caster",          False, False),
        ("Crude Steel(Tot)",    "Total Crude Steel",     True,  False),
        ("Saleable Steel",      "Saleable Steel",        True,  False),
        ("Finished Steel",      "Finished Steel",        False, False),
        # ASP has no separate "Saleable Semis" item — semi-finished steel is
        # the portion of Saleable Steel that isn't yet Finished Steel.
        ("Semi-finished steel", ("SUB", "Saleable Steel", "Finished Steel"), False, False),
        ("Saleable Steel Despatch", _DESPATCH, False, False),
    ]),
    ("SSP", [
        ("Crude Steel",         "Total Crude Steel",     True,  False),
        ("Saleable Steel",      "Saleable Steel",        True,  False),
        ("Saleable Steel Despatch", _DESPATCH, False, False),
    ]),
    ("VISL", [
        ("Saleable Steel",           "Saleable Steel",           True,  False),
        ("Finished Steel",           "Finished Steel",           False, False),
        ("Saleable Steel Despatch", _DESPATCH, False, False),
    ]),
    # SAIL-level Finished Steel by Conversion (plant_name 'SAIL', item
    # 'Conversion') — added into SAIL's Finished Steel on page 5.
    ("CONV", [
        ("Finished Steel by Conversion", ("AGG", "Conversion", ["SAIL"]), False, False),
    ]),
]

# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------

def _one(cur, table, plant, item, month):
    tbl = "actual" if table == "act" else "abp"
    r = rp.cell(cur, tbl, month, plant, item)
    return r[0] if r and r[0] is not None else None


def _sum_items(cur, table, plant, items, month):
    """Sum across multiple item names for one plant/month.

    Uses _get_single (not the plain _one lookup) so that each item name
    still benefits from alias/derived-value fallback — needed e.g. when a
    per-plant item list mixes a plant's regular item names with one that
    has a _PLAN_ALIASES/_ITEM_ALT_NAMES entry (like BSP's "SMS-2"/"SMS-3").
    """
    total, found = 0.0, False
    for it in items:
        v = _get_single(cur, table, plant, it, month)
        if v is not None:
            total += v
            found = True
    return total if found else None


import calendar as _cal
import math as _math

def _days(month_str):
    try:
        y, m = int(month_str[:4]), int(month_str[5:7])
        return _cal.monthrange(y, m)[1]
    except Exception:
        return 30


_FS_ALIAS = frozenset({"SSP", "VISL"})

# Plan table uses different (more granular) item names for some BSP SMS items.
# Maps (plant, actual_item_name) -> list of plan item names to sum.
_PLAN_ALIASES = {
    ("BSP", "SMS-2"): ["SMS-2 BLOOM", "SMS-2 SLAB"],
    # canonical casing per normalize_item_name (BILLET -> Billet)
    ("BSP", "SMS-3"): ["SMS-3 Billet105", "SMS-3 Billet150", "SMS-3 BLOOM(CV1&2)"],
}

# Some months were entered under a differently-cased/spelled item name.
# Maps (plant, item) -> alternate names to try (fallback, not summed — only
# used when the primary name has no data for that month).
_ITEM_ALT_NAMES = {
    ("DSP", "Bottom Pouring Ingot"): ["BOTTOM_POURING_INGOT"],
    ("ASP", "Total Caster"): ["Concast"],
}

# Some (plant, item) combos aren't tracked directly — derive them as
# (item_a - item_b) using items that ARE tracked. Used as a last-resort
# fallback (e.g. ASP's plan table has "Total Crude Steel" and "Concast"
# but no "Ingot Steel"; Total Crude Steel = Ingot + Concast, so
# Ingot = Total Crude Steel - Concast).
_ITEM_DERIVED_DIFF = {
    ("ASP", "Ingot Steel"): ("Total Crude Steel", "Concast"),
}


def _get_single(cur, table, plant, item, month):
    """Single plant, single item. SSP/VISL fall back to Saleable Steel for Finished Steel."""
    tbl = "actual" if table == "act" else "abp"

    # Plan table may use different item names for certain plant/item combos
    if table != "act":
        alias_items = _PLAN_ALIASES.get((plant, item))
        if alias_items:
            return _sum_items(cur, table, plant, alias_items, month)

    r = rp.cell(cur, tbl, month, plant, item)
    if r and r[0] is not None:
        return r[0]
    for alt in _ITEM_ALT_NAMES.get((plant, item), []):
        r = rp.cell(cur, tbl, month, plant, alt)
        if r and r[0] is not None:
            return r[0]
    if item == "Finished Steel" and plant in _FS_ALIAS:
        r = rp.cell(cur, tbl, month, plant, "Saleable Steel")
        return r[0] if r and r[0] is not None else None
    diff = _ITEM_DERIVED_DIFF.get((plant, item))
    if diff:
        item_a, item_b = diff
        va = _get_single(cur, table, plant, item_a, month)
        vb = _get_single(cur, table, plant, item_b, month)
        return (va - vb) if (va is not None and vb is not None) else None
    return None


def _get_agg(cur, table, item, plants, month):
    """Sum across multiple plants.

    item may be:
      str            – same item name for every plant
      list[str]      – sum of these item names, for every plant
      dict           – {plant: item_or_list_or_sub}, a different spec per
                       plant (used where plants store the same production
                       metric under different item names/granularity).
                       A dict value may itself be a ("SUB", item_a, item_b)
                       tuple for a plant whose figure is derived as a
                       difference of two of its own items.
    """
    total, found = 0.0, False
    for p in plants:
        it = item.get(p) if isinstance(item, dict) else item
        if it is None:
            continue
        if isinstance(it, tuple) and it[0] == "SUB":
            _, item_a, item_b = it
            va = _get_single(cur, table, p, item_a, month)
            vb = _get_single(cur, table, p, item_b, month)
            v = (va - vb) if (va is not None and vb is not None) else None
        elif isinstance(it, list):
            v = _sum_items(cur, table, p, it, month)
        else:
            v = _get_single(cur, table, p, it, month)
        if v is not None:
            total += v
            found = True
    return total if found else None


def _get(cur, table, plant, db_spec, month):
    """Dispatch based on db_spec type."""
    if db_spec is None:
        return None
    if isinstance(db_spec, tuple):
        kind = db_spec[0]
        if kind == "SUB":
            # Single-plant derived difference: (item_a - item_b) for `plant`.
            _, item_a, item_b = db_spec
            va = _get_single(cur, table, plant, item_a, month)
            vb = _get_single(cur, table, plant, item_b, month)
            return (va - vb) if (va is not None and vb is not None) else None
        if kind == "PLAN_OF":
            # (act_spec, plan_spec): actuals from one spec, plan from another.
            _, act_spec, plan_spec = db_spec
            return _get(cur, table, plant, act_spec if table == "act" else plan_spec, month)
        if kind == "AGG_DIFF":
            # Difference of two other db_specs (each may itself be an AGG).
            _, spec_a, spec_b = db_spec
            va = _get(cur, table, plant, spec_a, month)
            vb = _get(cur, table, plant, spec_b, month)
            return (va - vb) if (va is not None and vb is not None) else None
        _, item, plants = db_spec
        return _get_agg(cur, table, item, plants, month)
    if isinstance(db_spec, list):
        return _sum_items(cur, table, plant, db_spec, month)
    return _get_single(cur, table, plant, db_spec, month)


def _ytd_sum(cur, table, plant, db_spec, months):
    total, found = 0.0, False
    for m in months:
        v = _get(cur, table, plant, db_spec, m)
        if v is not None:
            total += v
            found = True
    return total if found else None


def _ytd_nos(cur, table, plant, db_spec, months):
    """Weighted average of nos/day over the given months, day-weighted."""
    tw, td = 0.0, 0
    for m in months:
        v = _get(cur, table, plant, db_spec, m)
        if v is not None:
            days = _days(m)
            tw += v * days
            td += days
    return tw / td if td > 0 else None


_ONE_DP_LABELS  = {"Pig Iron", "Ingot", "Ingot steel"}
_ONE_DP_PLANTS  = frozenset({"ASP", "SSP", "VISL"})


def _is_one_dp(label: str, plant: str = "") -> bool:
    return label in _ONE_DP_LABELS or plant in _ONE_DP_PLANTS


def _fmt(v, one_dp: bool = False):
    if v is None:
        return ""
    try:
        f = float(v)
        if one_dp:
            one_dec = int(_math.floor(f * 10 + 0.5)) / 10
            return f"{one_dec:.1f}"
        return str(int(_math.floor(f + 0.5)))
    except Exception:
        return ""


def _pct(a, p):
    if a is None or p is None or p == 0:
        return ""
    try:
        return str(int(_math.floor(float(a) / float(p) * 100 + 0.5)))
    except Exception:
        return ""


def _growth(curr, prev):
    """%Gr. over last year; "-" when last year is 0 (e.g. a unit commissioned
    since), blank when either figure is missing."""
    if curr is None or prev is None:
        return ""
    if prev == 0:
        return "-"
    try:
        return str(int(_math.floor((float(curr) - float(prev)) / abs(float(prev)) * 100 + 0.5)))
    except Exception:
        return ""


# ---------------------------------------------------------------------------
# Row computation
# ---------------------------------------------------------------------------

def _compute_row(cur, plant, db_item, is_nos_day, report_month, one_dp: bool = False):
    """
    Returns 11 values:
    [annual_plan, m_plan, m_actual, m_pct_ful,
     cply_act, pct_growth,
     ytd_plan, ytd_actual, ytd_pct_ful, ytd_cply, ytd_growth]
    """
    ytd_months = month_utils.get_ytd_months(report_month)
    all_fy = month_utils.get_fy_months(report_month)
    prev_month = month_utils.get_cply_month(report_month)
    prev_ytd_months = month_utils.get_ytd_months(prev_month)

    # Annual plan: sum of all 12 monthly plans, or day-weighted average for nos/day items
    if is_nos_day:
        ann_plan = _ytd_nos(cur, "plan", plant, db_item, all_fy)
    else:
        ann_plan = _ytd_sum(cur, "plan", plant, db_item, all_fy)

    # Monthly plan & actual
    m_plan = _get(cur, "plan", plant, db_item, report_month)
    m_actual = _get(cur, "act", plant, db_item, report_month)

    # CPLY (previous year same month actual)
    cply = _get(cur, "act", plant, db_item, prev_month)

    # YTD plan and actual
    if is_nos_day:
        ytd_plan   = _ytd_nos(cur, "plan", plant, db_item, ytd_months)
        ytd_actual = _ytd_nos(cur, "act",  plant, db_item, ytd_months)
        ytd_cply   = _ytd_nos(cur, "act",  plant, db_item, prev_ytd_months)
    else:
        ytd_plan   = _ytd_sum(cur, "plan", plant, db_item, ytd_months)
        ytd_actual = _ytd_sum(cur, "act",  plant, db_item, ytd_months)
        ytd_cply   = _ytd_sum(cur, "act",  plant, db_item, prev_ytd_months)

    return [
        _fmt(ann_plan, one_dp),
        _fmt(m_plan, one_dp),
        _fmt(m_actual, one_dp),
        _pct(m_actual, m_plan),
        _fmt(cply, one_dp),
        _growth(m_actual, cply),
        _fmt(ytd_plan, one_dp),
        _fmt(ytd_actual, one_dp),
        _pct(ytd_actual, ytd_plan),
        _fmt(ytd_cply, one_dp),
        _growth(ytd_actual, ytd_cply),
    ]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def _build_rows(plant_defs, report_month):
    conn = dbengine.connect()
    cur = conn.cursor()
    rows = []
    try:
        for plant, items in plant_defs:
            for label, db_item, is_bold, is_nos_day in items:
                values = _compute_row(cur, plant, db_item, is_nos_day, report_month, _is_one_dp(label, plant))
                rows.append({
                    "plant": plant,
                    "label": label,
                    "bold": is_bold,
                    "values": values,
                    # CONV (Finished Steel by Conversion) has no plant: its
                    # label spans the plant + item columns.
                    "span_label": plant == "CONV",
                })
    finally:
        conn.close()
    return rows


def generate_page5_rows(report_month: str) -> list:
    # Per-month reads are served from the report_context bulk load (the
    # request's, or one of its own when called alone).
    with report_context.activate(report_month):
        return _build_rows(PAGE5_PLANTS, report_month)


def generate_page6_rows(report_month: str) -> list:
    with report_context.activate(report_month):
        return _build_rows(PAGE6_PLANTS, report_month)


# ---------------------------------------------------------------------------
# Page 6 trend heatmap — the space freed up by moving RSP to page 5 is filled
# with a 5-plant x period heatmap of Crude Steel / (Hot Metal - Pig Iron/0.85
# - Hot Metal to ASP).
#
# X-axis: the last 3 complete FYs as a single ANNUAL (whole-year) ratio point
# each — sum of that FY's Crude Steel over sum of that FY's Hot Metal, not an
# average of 12 monthly ratios — followed by the current FY's individual
# months (Apr..report_month), one point per month. Mirrors the same
# "closed years get one summary figure, the live year gets month-by-month
# detail" convention page7_13.py's trend tables already use for historical
# vs. current-FY rows.
# ---------------------------------------------------------------------------

_MON_ABBR = ['', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
             'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']


def _fy_months_p6(fy_start_year: int) -> list:
    months = [f"{fy_start_year}-{m:02d}" for m in range(4, 13)]
    months += [f"{fy_start_year + 1}-{m:02d}" for m in range(1, 4)]
    return months


def _fetch_monthly_item(cur, plant: str, item: str, months: list) -> dict:
    return {rm: v for rm, v in rp.month_values(cur, "actual", plant, item, months) if v is not None}


def _sum_over(item_dict: dict, months: list):
    vals = [item_dict.get(m) for m in months]
    vals = [v for v in vals if v is not None]
    return sum(vals) if vals else None


def _ratio3(cs_v, hm_v, pcm_v, hm_asp_v):
    """Crude Steel / (Hot Metal − HM sent to PCM/Sand Pit/Dry Pit − Hot Metal
    sent to ASP) — HM sent to ASP is hot metal a plant (in practice, only DSP
    reports it) transfers out rather than converting to crude steel itself, so
    it's excluded from the denominator alongside the PCM figure. For every
    other plant hm_asp_v is None/0."""
    if cs_v is None or hm_v is None:
        return None
    denom = hm_v - (pcm_v or 0) - (hm_asp_v or 0)
    return round(cs_v / denom, 4) if denom else None


_PCM_KEY = "hm_to_pcm_sandpit_drypit"


def _fetch_pcm_monthly(cur, plant: str, pig: dict, months: list) -> dict:
    """{month: HM sent to PCM/Sand Pit/Dry Pit} — the month's figure from the
    Key Parameters manual entry (techno_data General, '000 T); a month with
    none entered falls back to Pig Iron / 0.85 (the HM that pig iron took)."""
    manual = {}
    for _p, rm, tj in rt.unit_plants_months_rows(cur, "General", [plant], months):
        v = _json.loads(tj).get("month", {}).get(_PCM_KEY)
        if v is not None:
            manual[rm] = v
    out = {}
    for mo in months:
        if mo in manual:
            out[mo] = manual[mo]
        elif pig.get(mo) is not None:
            out[mo] = pig[mo] / 0.85
    return out


def _compute_ratio_series(report_month: str):
    """Returns (x_labels, fy_point_count, ratio3, cur_fy_label).
    fy_point_count is how many of the leading x_labels are annual FY points
    (always 3) — the rest are current-FY month labels."""
    y, m_num = int(report_month[:4]), int(report_month[5:7])
    cur_fy     = y if m_num >= 4 else y - 1
    hist_fys   = [cur_fy - 3, cur_fy - 2, cur_fy - 1]
    cur_months = [mo for mo in _fy_months_p6(cur_fy) if mo <= report_month]

    all_months = sorted({mo for fy in hist_fys for mo in _fy_months_p6(fy)} | set(cur_months))

    conn = dbengine.connect()
    cur  = conn.cursor()
    try:
        cs, hm, pcm, hm_asp = {}, {}, {}, {}
        for plant in _5P:
            cs[plant]     = _fetch_monthly_item(cur, plant, "Total Crude Steel", all_months)
            hm[plant]     = _fetch_monthly_item(cur, plant, "Hot Metal", all_months)
            pig = _fetch_monthly_item(cur, plant, "Pig Iron", all_months)
            pcm[plant]    = _fetch_pcm_monthly(cur, plant, pig, all_months)
            hm_asp[plant] = _fetch_monthly_item(cur, plant, "Hot Metal to ASP", all_months)
    finally:
        conn.close()

    x_labels = []
    ratio3 = {p: [] for p in _5P}

    def _yy(fy):
        return f"{fy % 100:02d}-{(fy + 1) % 100:02d}"

    for fy in hist_fys:
        x_labels.append(_yy(fy))
        fy_mo = _fy_months_p6(fy)
        for plant in _5P:
            cs_tot     = _sum_over(cs[plant], fy_mo)
            hm_tot     = _sum_over(hm[plant], fy_mo)
            pcm_tot    = _sum_over(pcm[plant], fy_mo)
            hm_asp_tot = _sum_over(hm_asp[plant], fy_mo)
            ratio3[plant].append(_ratio3(cs_tot, hm_tot, pcm_tot, hm_asp_tot))

    for mo in cur_months:
        x_labels.append(_MON_ABBR[int(mo[5:7])])
        for plant in _5P:
            ratio3[plant].append(_ratio3(
                cs[plant].get(mo), hm[plant].get(mo), pcm[plant].get(mo), hm_asp[plant].get(mo),
            ))

    # Last column: the current FY till the report month, a ratio of sums like
    # the FY columns (not an average of the monthly ratios).
    # A complete FY (March) reads as a plain "YY-YY" like the past-FY columns.
    if m_num == 3:
        till = _yy(cur_fy)
    else:
        till = "Apr" if len(cur_months) == 1 else f"Apr&ndash;{_MON_ABBR[m_num]}"
    x_labels.append(till)
    for plant in _5P:
        ratio3[plant].append(_ratio3(
            _sum_over(cs[plant], cur_months), _sum_over(hm[plant], cur_months),
            _sum_over(pcm[plant], cur_months), _sum_over(hm_asp[plant], cur_months),
        ))

    return x_labels, len(hist_fys), ratio3, f"FY{_yy(cur_fy)}"


def hm_to_pcm_ytd(report_month: str) -> dict:
    """{plant: HM sent to PCM/Sand Pit/Dry Pit, Apr..report_month} — the same
    monthly series (manual entry, else Pig Iron/0.85) the CS to HM ratio uses."""
    y, m_num = int(report_month[:4]), int(report_month[5:7])
    cur_fy = y if m_num >= 4 else y - 1
    months = [mo for mo in _fy_months_p6(cur_fy) if mo <= report_month]
    conn = dbengine.connect()
    cur = conn.cursor()
    try:
        return {p: _sum_over(_fetch_pcm_monthly(
                    cur, p, _fetch_monthly_item(cur, p, "Pig Iron", months), months), months)
                for p in _5P}
    finally:
        conn.close()


def cs_hm_ratio_ytd(report_month: str) -> dict:
    """{plant: CS/HM ratio, Apr..report_month} — the heatmap's last column,
    also printed on the Inter Plant Performance Comparison page."""
    return {p: vals[-1] for p, vals in _compute_ratio_series(report_month)[2].items()}


# Sequential slate ramp (light -> dark), built around the %Gr columns' own
# fill (colors_config.json perf_gr_bg, #e2e8f0) so this heatmap reads as the
# same family as the "Plant Wise Item Wise Production" table above it, per
# direct instruction: lower ratios lighter than that fill, higher ratios
# darker. Cells snap to the nearest step rather than interpolating freehand.
# Stops at #475569 (not near-black) to keep ink coverage down on this
# print-only page; every cell prints its value anyway, so the darkest step
# only needs to read as "highest", not as solid fill.
def _seq_steps():
    from colors_loader import load_colors_config
    return ["#f8fafc", "#f1f5f9", load_colors_config()["perf_gr_bg"],
            "#cbd5e1", "#94a3b8", "#64748b", "#475569"]


def _contrast_text(hex_color: str) -> str:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255
    return "#0f172a" if luminance > 0.6 else "#ffffff"


def _heatmap_cell_color(v, lo, hi):
    if v is None:
        return None
    steps = _seq_steps()
    span = (hi - lo) or 1.0
    frac = max(0.0, min(1.0, (v - lo) / span))
    idx = round(frac * (len(steps) - 1))
    return steps[idx]


def _ratio_heatmap_html(x_labels: list, fy_point_count: int, series: dict, title: str,
                        cur_fy_label: str = "") -> str:
    """Plants (rows) x periods (columns) grid, one cell per ratio value,
    shaded on a single sequential slate ramp (light = lower ratio, dark =
    higher) with the value itself printed in the cell — a heatmap reads a
    5-plant x ~15-period grid far more legibly than 5 overlapping lines
    fighting for the same label space (see dataviz skill: magnitude over a
    grid -> heatmap, sequential one-hue color)."""
    all_vals = [v for vals in series.values() for v in vals if v is not None]
    if not all_vals:
        return (
            f'<div style="text-align:center;font-size:8pt;color:#94a3b8;'
            f'font-family:Arial,sans-serif;padding:10px;">{title} – no data</div>'
        )
    lo, hi = min(all_vals), max(all_vals)

    # Grid border lightened to a hairline gray (dataviz palette's gridline
    # role, #e1e0d9) — a solid #cbd5e1 border on every one of the ~90 cell
    # edges in this grid adds up; the lighter hairline still separates cells
    # without itself being a meaningful ink cost. Body cells' vertical
    # padding is 8.5px (was 3.5px): +10px per row takes the measured row
    # pitch from 20px to 30px, 1.5x, per direct instruction - page 6 has the
    # spare height below this block.
    _GRID_BORDER = "#e1e0d9"

    # The last column is the current FY till the report month (see
    # _compute_ratio_series): bold like the FY columns, set off by the same divider.
    ytd = len(x_labels) - 1

    def _sep(i):
        return "border-left:1px solid #1e293b;" if i in (fy_point_count, ytd) else ""

    # Two header rows: past FYs and the till-month column span both rows; the
    # current FY's name is merged over its month columns, which show the month only.
    def _th(i, lbl, attrs):
        return (f'<th {attrs} style="padding:2.5px 1.5px;border:1px solid {_GRID_BORDER};font-size:6.8px;'
                f'font-weight:{"bold" if i < fy_point_count or i == ytd else "600"};{_sep(i)}">{lbl}</th>')

    head_top = "".join(_th(i, x_labels[i], 'rowspan="2"') for i in range(fy_point_count))
    n_months = ytd - fy_point_count
    if n_months:
        head_top += (f'<th colspan="{n_months}" style="padding:2.5px 1.5px;border:1px solid {_GRID_BORDER};'
                     f'font-size:6.8px;font-weight:bold;{_sep(fy_point_count)}">{cur_fy_label}</th>')
    head_top += _th(ytd, x_labels[ytd], 'rowspan="2"')
    head_months = "".join(_th(i, x_labels[i], "") for i in range(fy_point_count, ytd))

    body_rows = []
    for plant, vals in series.items():
        cells = []
        for i, v in enumerate(vals):
            color = _heatmap_cell_color(v, lo, hi)
            bg = color or "#f8fafc"
            fg = _contrast_text(color) if color else "#94a3b8"
            text = f"{v:.3f}" if v is not None else "—"
            cells.append(
                f'<td style="padding:8.5px 1.5px;border:1px solid {_GRID_BORDER};{_sep(i)}'
                f'background:{bg};color:{fg};text-align:center;font-size:7px;'
                f'font-weight:{"bold" if i == ytd else "600"};">{text}</td>'
            )
        body_rows.append(
            f'<tr><td style="padding:8.5px 4px;border:1px solid {_GRID_BORDER};'
            f'background:#eef2f6;font-weight:bold;font-size:7.5px;">{plant}</td>'
            + "".join(cells) + '</tr>'
        )

    # Margin from the table above (this block sits right below page 6's
    # main plant-wise table) and the gap between the block's own
    # title/caption and its table were both near-zero (2px/1px/1px) —
    # widened per direct instruction so this section reads as its own
    # distinct block instead of butting straight up against the table
    # above it.
    return (
        '<div style="margin-top:16px;">'
        f'<div style="font-size:12pt;font-weight:bold;font-family:Arial,sans-serif;'
        f'color:#1e293b;margin-bottom:6px;">{title}</div>'
        '<table style="width:100%;border-collapse:collapse;font-family:Arial,sans-serif;">'
        f'<thead><tr><th rowspan="2" style="padding:2.5px 4px;border:1px solid {_GRID_BORDER};font-size:6.8px;">PLANT</th>'
        f'{head_top}</tr><tr>{head_months}</tr></thead>'
        f'<tbody>{"".join(body_rows)}</tbody>'
        '</table>'
        '<div style="text-align:center;font-size:10.5pt;font-weight:bold;color:#1e293b;'
        'font-family:Arial,sans-serif;margin-top:6px;">'
        'CS to HM Ratio = CS / (Total HM Production &minus; HM sent to PCM/Sandpit/Dry Pit &minus; HM sent to ASP)'
        '</div>'
        "</div>"
    )


def generate_page6_trend_charts_html(report_month: str) -> str:
    """Single heatmap table for the bottom of page 6 (replaces the former
    pair of stacked line graphs — see dataviz skill guidance: a 5-plant x
    ~15-period grid of a single ratio is a magnitude-over-a-grid job, which
    reads far better as a heatmap than as overlapping lines)."""
    x_labels, fy_point_count, ratio3, cur_fy_label = _compute_ratio_series(report_month)
    return _ratio_heatmap_html(
        x_labels, fy_point_count, ratio3,
        "CS to HM Ratio", cur_fy_label,
    )
