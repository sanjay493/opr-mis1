"""
"SAIL Mines Production & Despatch Performance" — 7 tables covering Iron Ore
(production+despatch, plus sales), Coal (mines production, washery,
despatch) and Flux (limestone/dolomite production + despatch), each a
cumulative April-<report month> view against Annual Plan (APP) and the
corresponding period last year (CPLY), per direct instruction.

Every "production"-kind table's row (APP, Act., %FF, CPLY, %Grth) is built
from monthly Actual + Plan summed April->report_month (same YTD convention
as page4.py's "YTD APP"/"YTD Actual" columns), CPLY is the same sum for
last FY's April->same month (db.get_cply_month, one call per YTD month so a
report month early in the FY still gets the right prior-year months).
"flow"-kind tables would skip APP/%FF entirely (just Act./CPLY/%Grth) — per
direct instruction, every despatch/sales section now carries its own Plan
too, so every section here is currently 'production'-kind; 'flow' stays
supported (not deleted) in case a future section genuinely has no plan
figure.

Every section except Iron Ore Production/Despatch and Sales of Iron Ore is
entered via the SAIL Mines Entry data-entry page (db.sail_mines_monthly).
Those four (Iron Ore Production, Iron Ore Despatch, Sales' Booked Quantity,
Sales' Despatch) are the odd ones out (per direct instruction, 2026-08-26):
they're rolled up at read time from the mine-level tables (11 mines' worth
of Lump/Fines production and all-materials despatch, entered via the
separate Iron Ore Mines Production & Despatch form) via
db.get_iron_ore_group_rollup_monthly and db.get_iron_ore_sales_group_
rollup_monthly, NOT from sail_mines_monthly — see those functions'
docstrings for exactly what each column means at this rolled-up group
level (per direct instruction, 2026-09-12, revised 2026-09-17: Production
is not just fresh Lump+Fines — it also folds in Dump Fines despatch to
SALES or CAPTIVE (GUA), Tailings despatch to SALES, and Pellets despatch
of any end_use (DALLI), since none of those has a production entry of its
own). The SAIL Mines Entry form no longer has "Iron Ore Mines Performance"
or "Sales of Iron Ore" inputs — both moved to the mine-level form above
(Iron Ore Production/Despatch AND Sales' Booked Quantity/Despatch are now
entered there, then rolled up to group level here; only Sales' old
"Auction" item, renamed "Booked Quantity", needed a brand new mine-level
table — see mines_booked_qty_actual_monthly / mines_booked_qty_plan_monthly).

Iron Ore Production (table 1) additionally carries a DESPATCH column group
per mine group (per direct instruction) — a second section (iron_ore_
despatch, same 4 items) whose rows are merged into table 1's rows as extra
columns rather than rendered as their own table (see "merge_into" below);
the resulting table has kind='production_despatch' and a "column_groups"
list (PRODUCTION + DESPATCH) instead of a flat "columns" list. Both groups
now carry the full APP/Act./%FF/CPLY/%Grth span (per direct instruction,
the despatch side previously only had Act./CPLY/%Grth) since iron_ore_
despatch is 'production'-kind too.

Table 2 (Sales of Iron Ore) uses the exact same merge_into mechanism (per
direct instruction, 2026-08-26) — its two column groups are labelled
BOOKED QTY / DESPATCH instead of PRODUCTION / DESPATCH (see each section's
"group_label", defaulting to "PRODUCTION"/"DESPATCH" when unset) since
"Booked Quantity" replaced the old flat "Auction" item. Its Despatch column
means despatch to the SALES end-use specifically (a subset of table 1's
Despatch, which sums every end-use) — see
db.get_iron_ore_sales_group_rollup_monthly's docstring.

A few rows are computed, never entered directly:
  - Coal Mines Production's "Total" = Raw Coking Coal + Thermal Coal.
  - Washery's "Yield (Clean Coal/Raw Coal)" = Clean Coal / Input Raw Coal
    x100 — computed for Actual/APP/CPLY the same way, before %FF/%Grth are
    derived from those (not an independently entered %), and displayed
    with 1 decimal (a %) rather than the tonnage tables' whole T.
  - Iron Ore Production's "SAIL" row (both production and despatch column
    groups) = CGoM + OGoM + JGoM, per direct instruction (2026-08-24) —
    unlike Cost Trend's SAIL row (see page_cost_trend.py), which stays a
    directly-entered figure.
"""
import math

from repo import mines as rmn
import month_utils
import hardcoded_loader

# Fixed-order categorical hues from pdf.py's _BADGE_COLORS / globals.css's
# .dept-badge.grp-N (already validated per the dataviz skill's six-check
# gate) — reused here so this page's charts stay consistent with the rest of
# the report. Re-checked as a 4-slot categorical palette
# (validate_palette.js "#2a78d6,#eb6834,#1baf7a,#eda100" --mode light → all
# pass; the sub-3:1 surface-contrast WARN is covered by the direct value/
# %-labels every chart carries).
_C_IRON_ORE = "#2a78d6"   # blue
_C_CLEAN_COAL = "#eb6834"  # orange
_C_FLUX = "#1baf7a"        # aqua
_C_SALES = "#eda100"       # yellow
_C_SALES_DARK = "#a66900"  # darker shade of _C_SALES, for the waterfall's own YTD-total bar
_C_BALANCE = "#cbd5e1"     # neutral gray, for the waterfall's remaining-gap-to-target bar

# The 3-year trend bars (_mines_charts_html) cover the 3 complete FYs before
# the report's FY: FY 25-26 onward from the DB (_db_fy_trend_mt), earlier FYs
# from hardcoded_config.json's "sail_mines" section (2026-12-15). Read via
# hardcoded_loader inside the functions below so edits need no restart. The iron-ore group Sales of Iron Ore table used to
# be hardcoded here too (same section, "iron_ore_group_kt") but was
# restored to the live mine-level rollup on 2026-10-17 — see
# generate_sail_mines().
#
# The despatch-mix donuts USED to be hardcoded here too, but are now live
# (per direct instruction, 2026-09-17) — db.get_iron_ore_despatch_mix,
# summed across every mine/material/transport-mode and grouped by
# end_use_code. _DESPATCH_MIX_CATS/_END_USE_CODES below are a fixed
# 3-slice order (Captive / Conversion Agent / Sales); the colours stay a
# plain presentation constant.
_DESPATCH_MIX_COLORS = [_C_IRON_ORE, _C_CLEAN_COAL, _C_SALES]
_DESPATCH_MIX_CATS = ["Captive", "Conversion Agent", "Sales"]
_DESPATCH_MIX_END_USE_CODES = ["CAPTIVE", "PELLET_CONV", "SALES"]

# Every (section key, item) pair listed under "items" is entered directly
# via the SAIL Mines Entry data-entry page; "derived" rows are computed
# from those and never entered (see module docstring). kind='production'
# tables show APP/Act./%FF/CPLY/%Grth; kind='flow' tables (despatch/sales)
# show just Act./CPLY/%Grth. A section with "merge_into" set is never its
# own table — its rows fold into the named section's table as an extra
# DESPATCH column group instead (see _merge_despatch_columns).
# Flux is entered per mine (KTR / Nandani limestone, Hirri dolomite — see
# mines_performance.py, which shows them separately) but this page keeps
# its two Limestone / Dolomite rows: a section's "sources" maps a row to
# the entered items it sums (default: the row's own item).
_FLUX_SOURCES = {"Limestone": ["KTR Limestone", "Nandani Limestone"], "Dolomite": ["Hirri Dolomite"]}

SAIL_MINES_SECTIONS = [
    {
        "key": "iron_ore_prod", "title": "Iron Ore Mines Performance", "kind": "production",
        "items": ["CGoM", "OGoM", "JGoM"],
        "derived": [{"label": "SAIL", "kind": "sum", "of": ["CGoM", "OGoM", "JGoM"]}],
    },
    {
        "key": "iron_ore_despatch", "kind": "production",
        "items": ["CGoM", "OGoM", "JGoM"],
        "derived": [{"label": "SAIL", "kind": "sum", "of": ["CGoM", "OGoM", "JGoM"]}], "merge_into": "iron_ore_prod",
    },
    {
        "key": "iron_ore_sales", "title": "Sales of Iron Ore", "kind": "production", "group_label": "BOOKED QTY",
        "items": ["CGoM", "OGoM", "JGoM"],
        "derived": [{"label": "SAIL", "kind": "sum", "of": ["CGoM", "OGoM", "JGoM"]}],
    },
    {
        "key": "iron_ore_sales_despatch", "kind": "production",
        "items": ["CGoM", "OGoM", "JGoM"],
        "derived": [{"label": "SAIL", "kind": "sum", "of": ["CGoM", "OGoM", "JGoM"]}], "merge_into": "iron_ore_sales",
    },
    {
        "key": "coal_prod", "title": "Coal Mines Production Performance", "kind": "production",
        "items": ["Raw Coking Coal", "Thermal Coal"],
        "derived": [{"label": "Total", "kind": "sum", "of": ["Raw Coking Coal", "Thermal Coal"]}],
    },
    {
        "key": "washery", "title": "Washery Performance", "kind": "production",
        "items": ["Input Raw Coal", "Clean Coal"],
        "derived": [{
            "label": "Yield (Clean Coal/Raw Coal)", "kind": "ratio", "value_fmt": "pct",
            "numerator": "Clean Coal", "denominator": "Input Raw Coal",
        }],
    },
    {
        "key": "coal_despatch", "title": "Despatch of Clean Coal & Thermal Coal (incl. Middlings)", "kind": "production",
        "items": ["Clean Coal", "Thermal"],
        "derived": [],
    },
    {
        "key": "flux_prod", "title": "Flux Production & Despatch (Limestone & Dolomite)", "kind": "production",
        "items": ["Limestone", "Dolomite"],
        "sources": _FLUX_SOURCES,
        "derived": [{"label": "Total", "kind": "sum", "of": ["Limestone", "Dolomite"]}],
    },
    {
        "key": "flux_despatch", "kind": "production",
        "items": ["Limestone", "Dolomite"],
        "sources": _FLUX_SOURCES,
        "derived": [{"label": "Total", "kind": "sum", "of": ["Limestone", "Dolomite"]}],
        "merge_into": "flux_prod",
    },
]

# Sales of Iron Ore (Booked Qty / Despatch) — CGoM/OGoM/JGoM — is rolled up
# live from db.get_iron_ore_sales_group_rollup_monthly (restored 2026-10-17,
# now that real mine-level Booked Quantity actuals exist — see
# generate_sail_mines()). "SAIL" rows stay derived (sum of the three
# groups). (Iron Ore Production/Despatch itself was restored to the live
# mine-level rollup on 2026-09-12 — see generate_sail_mines().)

_MON_ABBR = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
             "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _fmt_t(v):
    return None if v is None else f"{v:,.0f}"


def _fmt_pct(v):
    return None if v is None else f"{v:,.1f}"


def _sum_or_none(values) -> "float | None":
    present = [v for v in values if v is not None]
    return sum(present) if present else None


def _ytd_sum(monthly: dict, section: str, item: str, months: list, field: str):
    """Sum monthly[m][section][item][field] across months, skipping any
    month with no entry — None only if every month is missing."""
    return _sum_or_none(monthly.get(m, {}).get(section, {}).get(item, {}).get(field) for m in months)


def _leaf_values(monthly: dict, cply_monthly: dict, section: str, item: str,
                  ytd_months: list, cply_months: list, kind: str):
    """-> (app, actual, cply) raw YTD sums for one directly-entered item."""
    actual = _ytd_sum(monthly, section, item, ytd_months, "actual")
    app = _ytd_sum(monthly, section, item, ytd_months, "plan") if kind == "production" else None
    cply = _ytd_sum(cply_monthly, section, item, cply_months, "actual")
    return app, actual, cply


def _pct_ful(app, actual):
    if app in (None, 0) or actual is None:
        return None
    return actual / app * 100


def _pct_growth(actual, cply):
    if cply in (None, 0) or actual is None:
        return None
    return (actual - cply) / cply * 100


def _ratio(numerator, denominator):
    if numerator is None or denominator in (None, 0):
        return None
    return numerator / denominator * 100


def _columns_for(kind: str) -> list:
    return ["APP", "Act.", "%FF", "CPLY", "%Grth"] if kind == "production" else ["Act.", "CPLY", "%Grth"]


def _row(label: str, app, actual, cply, kind: str, value_fmt: str = "t", bold: bool = False) -> dict:
    fmt = _fmt_pct if value_fmt == "pct" else _fmt_t
    row = {
        "label": label,
        "bold": bold,
        "actual": fmt(actual),
        "cply": fmt(cply),
        "pct_growth": _fmt_pct(_pct_growth(actual, cply)),
    }
    if kind == "production":
        row["app"] = fmt(app)
        row["pct_ful"] = _fmt_pct(_pct_ful(app, actual))
    return row


def _num(v: float) -> str:
    """Compact number: drop trailing zeros (25.4, 0.345, 3), keep >=2 sig
    figs for sub-1 values."""
    if v == int(v):
        return f"{int(v)}"
    return f"{v:.3f}".rstrip("0").rstrip(".")


def _mini_bar_svg(title: str, labels: list, values: list, color: str) -> str:
    """One small single-series bar chart with its own y-scale — the title
    names the series so no legend is needed; each bar carries a direct value
    label (dataviz: selective direct labels, not a grid). vw/vh are a
    viewBox only; the SVG scales to its grid cell."""
    vw, vh = 170, 122
    ml, mr, mt, mb = 6, 6, 24, 16
    cw, ch = vw - ml - mr, vh - mt - mb
    yhi = max(values) * 1.28 if any(values) else 1.0
    n = len(values)
    slot = cw / n
    bw = min(34.0, slot * 0.5)
    baseline = mt + ch

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {vw} {vh}" '
           f'style="width:100%;height:auto;display:block;">']
    out.append(f'<text x="{vw / 2:.0f}" y="10" text-anchor="middle" font-size="8.3" font-weight="bold" '
               f'font-family="Arial,sans-serif" fill="#1e293b">{title}</text>')
    out.append(f'<line x1="{ml}" y1="{baseline:.1f}" x2="{vw - mr}" y2="{baseline:.1f}" '
               f'stroke="#94a3b8" stroke-width="0.6"/>')
    for i, (lab, v) in enumerate(zip(labels, values)):
        cx = ml + i * slot + slot / 2
        bh = max(1.5, ch * v / yhi)
        by = baseline - bh
        r = min(3.0, bw / 2, bh)
        out.append(
            f'<path d="M{cx - bw / 2:.1f},{baseline:.1f} L{cx - bw / 2:.1f},{by + r:.1f} '
            f'Q{cx - bw / 2:.1f},{by:.1f} {cx - bw / 2 + r:.1f},{by:.1f} '
            f'L{cx + bw / 2 - r:.1f},{by:.1f} Q{cx + bw / 2:.1f},{by:.1f} {cx + bw / 2:.1f},{by + r:.1f} '
            f'L{cx + bw / 2:.1f},{baseline:.1f} Z" fill="{color}"/>')
        out.append(f'<text x="{cx:.1f}" y="{by - 3.5:.1f}" text-anchor="middle" font-size="8" '
                   f'font-weight="bold" font-family="Arial,sans-serif" fill="#1e293b">{_num(v)}</text>')
        out.append(f'<text x="{cx:.1f}" y="{baseline + 12:.1f}" text-anchor="middle" font-size="7.2" '
                   f'font-family="Arial,sans-serif" fill="#475569">{lab}</text>')
    out.append("</svg>")
    return "".join(out)


def _share_donut_svg(title: str, cats: list, values: list, colors: list) -> str:
    """Composition donut (3 slices) with a side legend (swatch · category ·
    value). 2px white ring between slices (dataviz mark spec); % labels only
    on slices with room; the FY/period total sits in the hole. Landscape
    viewBox — donut left, legend right."""
    vw, vh = 262, 134
    cx, cy, r_out, r_in = 64.0, 70.0, 40.0, 22.5
    total = sum(values) or 1.0

    def polar(r, deg):
        a = math.radians(deg)
        return cx + r * math.sin(a), cy - r * math.cos(a)

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {vw} {vh}" '
           f'style="width:100%;height:auto;display:block;">']
    out.append(f'<text x="{vw / 2:.0f}" y="11" text-anchor="middle" font-size="8.3" font-weight="bold" '
               f'font-family="Arial,sans-serif" fill="#1e293b">{title}</text>')
    ang = 0.0
    for cat, v, col in zip(cats, values, colors):
        sweep = v / total * 360.0
        a0, a1 = ang, ang + sweep
        large = 1 if sweep > 180 else 0
        x1o, y1o = polar(r_out, a0)
        x2o, y2o = polar(r_out, a1)
        x1i, y1i = polar(r_in, a1)
        x2i, y2i = polar(r_in, a0)
        out.append(f'<path d="M {x1o:.2f} {y1o:.2f} A {r_out} {r_out} 0 {large} 1 {x2o:.2f} {y2o:.2f} '
                   f'L {x1i:.2f} {y1i:.2f} A {r_in} {r_in} 0 {large} 0 {x2i:.2f} {y2i:.2f} Z" '
                   f'fill="{col}" stroke="#ffffff" stroke-width="2"/>')
        if sweep >= 26:
            lx, ly = polar((r_out + r_in) / 2, (a0 + a1) / 2)
            out.append(f'<text x="{lx:.1f}" y="{ly + 3.5:.1f}" text-anchor="middle" font-size="9" '
                       f'font-weight="bold" font-family="Arial,sans-serif" fill="#ffffff">'
                       f'{v / total * 100:.0f}%</text>')
        ang = a1
    out.append(f'<text x="{cx:.1f}" y="{cy + 4:.1f}" text-anchor="middle" font-size="11" font-weight="bold" '
               f'font-family="Arial,sans-serif" fill="#1e293b">{_num(round(total, 2))}</text>')

    lx0, ly0 = 122, 44
    for i, (cat, v) in enumerate(zip(cats, values)):
        y = ly0 + i * 21
        out.append(f'<rect x="{lx0}" y="{y - 8:.0f}" width="10" height="10" rx="1.5" fill="{colors[i]}"/>')
        out.append(f'<text x="{lx0 + 15}" y="{y:.0f}" font-size="8" font-family="Arial,sans-serif" '
                   f'fill="#334155">{cat}</text>')
        out.append(f'<text x="{vw - 6}" y="{y:.0f}" text-anchor="end" font-size="8" '
                   f'font-family="Arial,sans-serif" font-weight="bold" fill="#1e293b">'
                   f'{_num(v)}  ({v / total * 100:.0f}%)</text>')
    out.append("</svg>")
    return "".join(out)


def _sales_waterfall_svg(title: str, report_month_label: str, report_month_actual: float,
                          ytd_actual: float, target: float) -> str:
    """3-bar waterfall/bridge chart per direct instruction (2026-09-15):
    just the report month's own sales, the April-report_month cumulative
    ("Till <mon> Sales", bold) and, if the target hasn't been reached yet,
    a "Balance to Target" bar in neutral gray bridging the cumulative up to
    the dashed Annual Plan target line — replaces the earlier month-by-month
    build-up (one bar per YTD month) with just these 3 rows, compact enough
    to sit beside the Coal Despatch table rather than needing its own row.

    Horizontal bars (rows stacked vertically, each bar itself running
    left-to-right along the tonnage axis) per direct instruction. The svg
    itself carries height:100% + preserveAspectRatio="none" (rather than
    the usual height:auto that preserves the viewBox aspect ratio) per
    direct instruction (2026-09-15) — its host div sits beside the
    Despatch table in a stretch-aligned flex row (see sail_mines.html /
    SailMinesTemplate.js), so the chart should spread to fill that div's
    full width AND height rather than floating at its own fixed aspect
    ratio with blank space below it.

    Returns "" when there's nothing to plot (no target and no actuals at
    all) rather than an empty/degenerate chart."""
    if not target and not report_month_actual and not ytd_actual:
        return ""

    report_month_actual = report_month_actual or 0.0
    ytd_actual = ytd_actual or 0.0
    segments = [  # (label, start, end, color, bold)
        (f"{report_month_label} Sales", 0.0, report_month_actual, _C_SALES, False),
        (f"Till {report_month_label} Sales", 0.0, ytd_actual, _C_SALES_DARK, True),
    ]
    balance = (target or 0.0) - ytd_actual
    if balance > 0:
        segments.append(("Balance to Target", ytd_actual, target, _C_BALANCE, False))

    n = len(segments)
    vw = 400
    # Margins/row-height widened (per direct instruction, 2026-09-17) to fit
    # the larger label/legend text below without clipping.
    ml, mr, mt, mb = 92, 60, 22, 3
    row_h = 18
    vh = mt + mb + n * row_h
    cw = vw - ml - mr
    xmax = max(target or 0.0, ytd_actual, 1.0) * 1.1
    bar_h = row_h * 0.62

    def xpos(v):
        return ml + cw * v / xmax

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {vw} {vh}" preserveAspectRatio="none" '
           f'style="width:100%;height:100%;display:block;">']
    out.append(f'<text x="{vw / 2:.0f}" y="10" text-anchor="middle" font-size="10" font-weight="bold" '
               f'font-family="Arial,sans-serif" fill="#1e293b">{title}</text>')

    if target:
        tx = xpos(target)
        out.append(f'<line x1="{tx:.1f}" y1="{mt - 1:.1f}" x2="{tx:.1f}" y2="{vh - mb + 2:.1f}" '
                   f'stroke="#64748b" stroke-width="1" stroke-dasharray="3,2"/>')
        out.append(f'<text x="{tx:.1f}" y="{mt - 5:.1f}" text-anchor="middle" font-size="8.2" '
                   f'font-family="Arial,sans-serif" fill="#334155">Target {_num(round(target))}</text>')

    for i, (lab, s, e, color, bold) in enumerate(segments):
        y = mt + i * row_h + (row_h - bar_h) / 2
        x0, x1 = xpos(min(s, e)), xpos(max(s, e))
        w = max(x1 - x0, 1.2)
        out.append(f'<rect x="{x0:.1f}" y="{y:.1f}" width="{w:.1f}" height="{bar_h:.1f}" rx="2" fill="{color}"/>')
        out.append(f'<text x="{ml - 6:.1f}" y="{y + bar_h / 2 + 3.0:.1f}" text-anchor="end" font-size="8.6" '
                   f'font-weight="{700 if bold else 400}" font-family="Arial,sans-serif" fill="#1e293b">{lab}</text>')
        val = e if bold else (e - s)
        out.append(f'<text x="{x1 + 4:.1f}" y="{y + bar_h / 2 + 3.0:.1f}" font-size="8.4" font-weight="600" '
                   f'font-family="Arial,sans-serif" fill="#1e293b">{_num(round(val))}</text>')

    out.append("</svg>")
    return "".join(out)


def _despatch_mix_values(report_months: list) -> list:
    """[Captive, Conversion Agent, Sales] million-T shares for one donut,
    live from db.get_iron_ore_despatch_mix — '000 T summed across every
    mine/material/transport-mode, grouped by end_use_code, divided by 1000
    and rounded to 3dp (million T) to match the page's other MT figures. A
    code with no despatch at all across these months reads as 0.0 (an empty
    donut slice) rather than None, since _share_donut_svg needs a number to
    plot."""
    mix = rmn.get_iron_ore_despatch_mix(report_months)
    return [round((mix.get(code) or 0.0) / 1000, 3) for code in _DESPATCH_MIX_END_USE_CODES]


_TREND_DB_FROM_FY = 2025  # FY 25-26 onward from the DB; earlier FYs from hardcoded_config.json


def _db_fy_trend_mt(fy_start: int) -> dict:
    """One full FY's totals in million T from the DB, same sources as this
    page's tables: Iron Ore = group rollup production, Clean Coal = washery
    Clean Coal, Flux = flux_prod (all sources), Sales Booking = booked qty."""
    months = month_utils.get_fy_months(f"{fy_start}-04")
    sm = rmn.get_sail_mines_monthly(months)
    io = rmn.get_iron_ore_group_rollup_monthly(months)
    sales = rmn.get_iron_ore_sales_group_rollup_monthly(months)

    def total(rows):
        return round(sum((v.get("actual") or 0.0) for v in rows) / 1000, 3)

    return {
        "iron_ore_prod_mt": total(v for m in months for v in io[m]["iron_ore_prod"].values()),
        "clean_coal_prod_mt": total(sm[m].get("washery", {}).get("Clean Coal", {}) for m in months),
        "flux_prod_mt": total(v for m in months for v in sm[m].get("flux_prod", {}).values()),
        "sales_booking_mt": total(v for m in months for v in sales[m]["iron_ore_sales"].values()),
    }


def _trend_series(report_month: str):
    """The 3 complete FYs before the report's FY -> (labels, {key: [mt, ...]})."""
    cfg = hardcoded_loader.section("sail_mines")
    cur = int(month_utils.get_fy_for_month(report_month)[:4])
    keys = ("iron_ore_prod_mt", "clean_coal_prod_mt", "flux_prod_mt", "sales_booking_mt")
    labels, series = [], {k: [] for k in keys}
    for fy in range(cur - 3, cur):
        label = f"FY {fy % 100:02d}-{(fy + 1) % 100:02d}"
        if fy >= _TREND_DB_FROM_FY:
            vals = _db_fy_trend_mt(fy)
        else:
            i = cfg["trend_fys"].index(label) if label in cfg["trend_fys"] else None
            vals = {k: (cfg[k][i] if i is not None else 0.0) for k in keys}
        labels.append(label)
        for k in keys:
            series[k].append(vals[k])
    return labels, series


def _mines_charts_html(report_month: str) -> str:
    """The chart cluster for this page: four independent single-series bar
    charts (Iron Ore / Clean Coal / Flux production + Sales booking, 3 FYs
    each, each on its own scale — still hard-coded, see hardcoded_config.json's
    "sail_mines" section) and two despatch-mix donuts, live from
    db.get_iron_ore_despatch_mix (per direct instruction, 2026-09-17): the
    prior complete FY (left) vs April-report_month of the current FY
    (right) — so the right donut always tracks the report month instead of
    going stale the way the old hardcoded Apr-Jul'26 snapshot did. One
    self-contained HTML fragment (inline styles only) so both the React view
    and the Jinja PDF template can drop it in verbatim."""
    fys, series = _trend_series(report_month)
    bars = [
        _mini_bar_svg("Iron Ore Production", fys, series["iron_ore_prod_mt"], _C_IRON_ORE),
        _mini_bar_svg("Clean Coal Production", fys, series["clean_coal_prod_mt"], _C_CLEAN_COAL),
        _mini_bar_svg("Flux Production", fys, series["flux_prod_mt"], _C_FLUX),
        _mini_bar_svg("Sales Booking", fys, series["sales_booking_mt"], _C_SALES),
    ]

    prev_fy_months = month_utils.get_fy_months(month_utils.get_cply_month(report_month))
    ytd_months = month_utils.get_ytd_months(report_month)
    prev_fy_label = f"FY {month_utils.get_fy_for_month(prev_fy_months[0])}"
    ytd_label = _mon_label(report_month)
    ytd_label = f"Apr-{ytd_label}"

    donuts = [
        _share_donut_svg(f"Despatch Mix — {label}", _DESPATCH_MIX_CATS,
                          _despatch_mix_values(months), _DESPATCH_MIX_COLORS)
        for label, months in ((prev_fy_label, prev_fy_months), (ytd_label, ytd_months))
    ]
    cell = 'border:1px solid #e2e8f0;border-radius:3px;padding:2px 4px;'
    grid = "".join(f'<div style="{cell}">{s}</div>' for s in bars)
    drow = "".join(f'<div style="{cell}">{s}</div>' for s in donuts)
    return (
        '<div style="font-family:Arial,sans-serif;margin-top:6px;">'
        '<div style="font-weight:700;font-size:9pt;margin:2px 0 4px;">Mines Performance'
        '<span style="font-weight:400;font-style:italic;font-size:7.5pt;color:#64748b;">'
        ' — 3-year trend &amp; iron-ore despatch mix (million tonnes)</span></div>'
        f'<div style="display:grid;grid-template-columns:repeat(4,1fr);gap:4px;">{grid}</div>'
        f'<div style="display:grid;grid-template-columns:repeat(2,1fr);gap:4px;margin-top:4px;">{drow}</div>'
        '</div>'
    )


def _mon_label(report_month: str) -> str:
    y, m = int(report_month[:4]), int(report_month[5:7])
    return f"{_MON_ABBR[m]}'{y % 100:02d}"


def _sales_waterfall_data(report_month: str) -> dict:
    """SAIL-wide (all 3 mine groups summed) Annual Plan target, the report
    month's own Actual, and the April-report_month cumulative Actual for
    Iron Ore 'Despatch — Sales to 3rd Party' — reads the real, live-entered
    data on /data-entry/mines-production-despatch:
    mines_despatch_actual_monthly/mines_despatch_plan_monthly filtered to
    end_use_code='SALES', via db.get_iron_ore_sales_group_rollup_monthly's
    own "iron_ore_sales_despatch" section (the same call generate_sail_mines()
    uses for the Sales of Iron Ore table itself, so this chart can never
    drift off that table's own figures). Plan
    already has no Rail/Road split at entry time ("Plan (Rail+Road)" is a
    single combined figure — see mines_despatch_plan_monthly's own schema),
    so summing it across groups/months for the FY total needs no further
    combining; Actual is per transport_mode but this rollup already sums
    that away."""
    fy_months = month_utils.get_fy_months(report_month)
    ytd_months = month_utils.get_ytd_months(report_month)
    rollup = rmn.get_iron_ore_sales_group_rollup_monthly(fy_months)

    def month_actual(rm):
        return sum(
            (v.get("actual") or 0.0)
            for v in rollup.get(rm, {}).get("iron_ore_sales_despatch", {}).values()
        )

    target = sum(
        (v.get("plan") or 0.0)
        for rm in fy_months
        for v in rollup.get(rm, {}).get("iron_ore_sales_despatch", {}).values()
    )
    report_month_actual = month_actual(report_month)
    ytd_actual = sum(month_actual(rm) for rm in ytd_months)
    return {"target": target, "report_month_actual": report_month_actual, "ytd_actual": ytd_actual}


def generate_sail_mines(report_month: str) -> dict:
    ytd_months = month_utils.get_ytd_months(report_month)
    cply_months = [month_utils.get_cply_month(m) for m in ytd_months]

    monthly = rmn.get_sail_mines_monthly(ytd_months)
    cply_monthly = rmn.get_sail_mines_monthly(cply_months)

    # Iron Ore Production/Despatch (iron_ore_prod / iron_ore_despatch) are
    # rolled up live from the mine-level tables via
    # db.get_iron_ore_group_rollup_monthly, NOT sail_mines_monthly (restored
    # 2026-09-12 now that real mine-level despatch actuals exist — see that
    # function's docstring for exactly what "Production" includes: fresh
    # Lump+Fines plus Dump Fines despatch to SALES or CAPTIVE, Tailings SALES
    # despatch, and Pellets despatch of any end_use, none of which has its
    # own production entry). Every other section stays on sail_mines_monthly.
    iron_ore_monthly = rmn.get_iron_ore_group_rollup_monthly(ytd_months)
    iron_ore_cply_monthly = rmn.get_iron_ore_group_rollup_monthly(cply_months)
    for mo in ytd_months:
        monthly.setdefault(mo, {})["iron_ore_prod"] = iron_ore_monthly[mo]["iron_ore_prod"]
        monthly[mo]["iron_ore_despatch"] = iron_ore_monthly[mo]["iron_ore_despatch"]
    for mo in cply_months:
        cply_monthly.setdefault(mo, {})["iron_ore_prod"] = iron_ore_cply_monthly[mo]["iron_ore_prod"]
        cply_monthly[mo]["iron_ore_despatch"] = iron_ore_cply_monthly[mo]["iron_ore_despatch"]

    # Sales of Iron Ore (iron_ore_sales / iron_ore_sales_despatch) is rolled
    # up live the same way, via db.get_iron_ore_sales_group_rollup_monthly
    # (restored 2026-10-17 now that real mine-level Booked Quantity actuals
    # exist — mines_booked_qty_actual_monthly/_plan_monthly, and despatch to
    # end_use_code='SALES' specifically, NOT every end-use like iron_ore_
    # despatch above). Same merge pattern as iron_ore_prod/iron_ore_despatch.
    iron_ore_sales_monthly = rmn.get_iron_ore_sales_group_rollup_monthly(ytd_months)
    iron_ore_sales_cply_monthly = rmn.get_iron_ore_sales_group_rollup_monthly(cply_months)
    for mo in ytd_months:
        monthly[mo]["iron_ore_sales"] = iron_ore_sales_monthly[mo]["iron_ore_sales"]
        monthly[mo]["iron_ore_sales_despatch"] = iron_ore_sales_monthly[mo]["iron_ore_sales_despatch"]
    for mo in cply_months:
        cply_monthly[mo]["iron_ore_sales"] = iron_ore_sales_cply_monthly[mo]["iron_ore_sales"]
        cply_monthly[mo]["iron_ore_sales_despatch"] = iron_ore_sales_cply_monthly[mo]["iron_ore_sales_despatch"]

    # hardcoded_config.json's "sail_mines" -> "iron_ore_group_kt" is now empty
    # (both sections above were live-rolled-up live as of 2026-10-17) but
    # stays wired in as a generic stopgap mechanism for Pass 1 below, same as
    # special_steel_physical/key_parameters elsewhere in this codebase.
    iron_ore_group = hardcoded_loader.section("sail_mines")["iron_ore_group_kt"]

    y, m = int(report_month[:4]), int(report_month[5:7])
    period_label = f"April-{_MON_ABBR[m]}'{y % 100:02d}"

    # Pass 1: compute every section's rows (by label) regardless of whether
    # it ends up as its own table or gets folded into another one below.
    section_rows = {}
    for section in SAIL_MINES_SECTIONS:
        raw = {}  # item/derived label -> (app, actual, cply) raw numbers
        rows = {}
        hardcoded = iron_ore_group.get(section["key"])
        for item in section["items"]:
            if hardcoded is not None:
                app, actual, cply = hardcoded[item]
            else:
                leaves = [_leaf_values(monthly, cply_monthly, section["key"], src, ytd_months, cply_months, section["kind"])
                          for src in section.get("sources", {}).get(item, [item])]
                app, actual, cply = (_sum_or_none(leaf[i] for leaf in leaves) for i in range(3))
            raw[item] = (app, actual, cply)
            rows[item] = _row(item, app, actual, cply, section["kind"], bold=(item == "SAIL"))

        for d in section.get("derived", []):
            value_fmt = d.get("value_fmt", "t")
            if d["kind"] == "sum":
                parts = [raw[i] for i in d["of"]]
                app = _sum_or_none(p[0] for p in parts) if section["kind"] == "production" else None
                actual = _sum_or_none(p[1] for p in parts)
                cply = _sum_or_none(p[2] for p in parts)
            else:  # "ratio"
                num, den = raw[d["numerator"]], raw[d["denominator"]]
                app = _ratio(num[0], den[0]) if section["kind"] == "production" else None
                actual = _ratio(num[1], den[1])
                cply = _ratio(num[2], den[2])
            rows[d["label"]] = _row(d["label"], app, actual, cply, section["kind"], value_fmt, bold=True)

        section_rows[section["key"]] = rows

    # Pass 2: emit one table per section, except sections with "merge_into"
    # (folded into the named section's table as a DESPATCH column group —
    # see iron_ore_despatch/iron_ore_prod in SAIL_MINES_SECTIONS above).
    tables = []
    for section in SAIL_MINES_SECTIONS:
        if "merge_into" in section:
            continue
        item_order = list(section["items"]) + [d["label"] for d in section.get("derived", [])]
        merge_section = next((s for s in SAIL_MINES_SECTIONS if s.get("merge_into") == section["key"]), None)

        if merge_section:
            desp_columns = _columns_for(merge_section["kind"])
            rows = []
            for label in item_order:
                prod_row = section_rows[section["key"]][label]
                desp_row = section_rows[merge_section["key"]].get(label, {})
                rows.append({
                    "label": label, "bold": prod_row["bold"],
                    "app": prod_row.get("app"), "actual": prod_row.get("actual"),
                    "pct_ful": prod_row.get("pct_ful"), "cply": prod_row.get("cply"),
                    "pct_growth": prod_row.get("pct_growth"),
                    "d_app": desp_row.get("app"), "d_actual": desp_row.get("actual"),
                    "d_pct_ful": desp_row.get("pct_ful"), "d_cply": desp_row.get("cply"),
                    "d_pct_growth": desp_row.get("pct_growth"),
                })
            tables.append({
                "key": section["key"], "title": section["title"], "kind": "production_despatch",
                "column_groups": [
                    {"label": section.get("group_label", "PRODUCTION"), "columns": _columns_for(section["kind"])},
                    {"label": merge_section.get("group_label", "DESPATCH"), "columns": desp_columns},
                ],
                "rows": rows,
            })
        else:
            tables.append({
                "key": section["key"], "title": section["title"], "kind": section["kind"],
                "columns": _columns_for(section["kind"]),
                "rows": [section_rows[section["key"]][label] for label in item_order],
            })

    wf = _sales_waterfall_data(report_month)
    sales_waterfall_svg = _sales_waterfall_svg(
        "Sales of Iron Ore — Despatch to 3rd Party ('000 T)",
        _mon_label(report_month), wf["report_month_actual"], wf["ytd_actual"], wf["target"],
    )

    return {
        "type": "sail_mines",
        "title": "SAIL Mines Production & Despatch Performance",
        "period_label": period_label,
        "unit": "'000 T",
        "tables": tables,
        "mines_charts_html": _mines_charts_html(report_month),
        "sales_waterfall_svg": sales_waterfall_svg,
    }
