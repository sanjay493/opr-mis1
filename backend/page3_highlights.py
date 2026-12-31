"""
Auto-generated "SAIL achieved best ... production" highlights for Page 3.

Scoped to ALL_PLANTS (all 8 plants) and, for Finished Steel, the extra
SAIL-level "Conversion" figure — matching exactly what compute_item_row /
db.get_sail_production_actual use for the production_table actuals shown
directly above this section, so the "at X MT" figures here always agree
with the ACT column on the same page.

Only one monthly total per item is fetched from the DB; every period
(calendar month / FY quarter / FY half / full FY) is then aggregated from
that in Python, so a single query does for all of it (and Conversion only
has to be merged in once).

Records are grouped into "sections" — one per period type that applies this
month (annual / all-time-monthly / half-yearly / all-time-quarterly /
same-quarter / same-month),
each keeping every item that qualified for it. Page 3 has a fixed amount of
room for this block, so sections are added highest-priority first (annual
best-ever > all-time monthly record > half-yearly > all-time quarterly record
> best for this quarter number > merely "best for this calendar month name", the last being weakest since it
doesn't have to beat other months) up to a line budget, and whichever
lowest-priority sections don't fit are dropped rather than truncated
mid-list — every included section still shows all of its items. Quarter/
half/FY sections are only even considered when `month` is that period's
closing month (Jun/Sep/Dec/Mar for quarters, Sep/Mar for halves, Mar for
FY).
"""
import datetime as _dt

import dbengine
from constants import ALL_PLANTS
from repo import production as rp

# Headline + bullet lines combined, across every section included. Tune this
# to whatever actually fits in Page 3's fixed layout alongside the
# production table / TE table / charts below it.
MAX_HIGHLIGHT_LINES = 9

# Lower = more prestigious record, included before a higher-numbered tier
# when the line budget can't fit every qualifying section.
_TIER_ANNUAL     = 1
_TIER_MONTH_EVER = 2
_TIER_HALF       = 3
_TIER_QUARTER_EVER = 4
_TIER_QUARTER    = 5
_TIER_MONTH_SAME = 6

# (db item_name, display name)
_ITEMS = [
    ('Hot Metal', 'Hot Metal'),
    ('Total Crude Steel', 'Crude Steel'),
    ('Saleable Steel', 'Saleable Steel'),
    ('Finished Steel', 'Finished Steel'),
]

_MON_FULL = ['', 'January', 'February', 'March', 'April', 'May', 'June',
             'July', 'August', 'September', 'October', 'November', 'December']
_MON_SHORT = ['', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
              'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

_Q_LABELS = {1: 'Q1 (Apr-Jun)', 2: 'Q2 (Jul-Sep)', 3: 'Q3 (Oct-Dec)', 4: 'Q4 (Jan-Mar)'}
_H_LABELS = {1: 'H1 (Apr-Sep)', 2: 'H2 (Oct-Mar)'}
_QNUM_OF_MONTH = {4: 1, 5: 1, 6: 1, 7: 2, 8: 2, 9: 2, 10: 3, 11: 3, 12: 3, 1: 4, 2: 4, 3: 4}


def _mon_label(ym):
    return f"{_MON_SHORT[int(ym[5:7])]}'{ym[2:4]}"


def _fy_start_of(ym):
    y, m = int(ym[:4]), int(ym[5:7])
    return y - 1 if m < 4 else y


def _fy_label(fy_start):
    return f"{fy_start}-{str(fy_start + 1)[2:]}"


def _fmt_mt(thousand_tonnes):
    return f"{thousand_tonnes / 1000:.3f}"


def _ph(lst):
    return ','.join(['%s'] * len(lst))


def _monthly_totals(cur, month: str) -> dict:
    """{item_name: {report_month: SAIL total}} for every month up to `month`
    — ALL_PLANTS null-skipped sum, Finished Steel plus Conversion."""
    monthly = {n: {} for n, _ in _ITEMS}
    for item, rm, total in rp.item_month_totals_upto(cur, list(monthly), ALL_PLANTS, month):
        if total is None or item not in monthly:
            continue
        monthly[item][rm] = monthly[item].get(rm, 0.0) + total

    # Finished Steel also includes the SAIL-level "Conversion" figure —
    # see db.get_sail_production_actual / _sail_conversion_actual.
    for rm, total in rp.sail_conversion_totals_upto(cur, month):
        if total is None:
            continue
        monthly['Finished Steel'][rm] = monthly['Finished Steel'].get(rm, 0.0) + total
    return monthly


def _month_records(monthly: dict, month: str) -> list:
    """Items whose `month` total is the best for its calendar month name —
    [{item, display, ever, line}], ever = also the best month of all time
    (then "Previous best" is the all-time runner-up, else the same-month one)."""
    mon_num = int(month[5:7])
    out = []
    for item, display in _ITEMS:
        rows = [{'period': _mon_label(rm), 'month': rm, 'total': t}
                for rm, t in monthly[item].items()]
        this_row = next((r for r in rows if r['month'] == month), None)
        if this_row is None:
            continue
        same_name = sorted((r for r in rows if int(r['month'][5:7]) == mon_num),
                            key=lambda r: r['total'], reverse=True)
        if not (same_name and same_name[0]['month'] == month):
            continue
        global_rank = sorted(rows, key=lambda r: r['total'], reverse=True)
        is_global_best = bool(global_rank) and global_rank[0]['month'] == month
        prev = (global_rank[1] if is_global_best and len(global_rank) > 1
                else (same_name[1] if len(same_name) > 1 else None))
        if prev is None:
            continue
        out.append({
            'item': item, 'display': display, 'ever': is_global_best,
            'line': f"{display} :: {_fmt_mt(this_row['total'])} MT "
                    f"(Previous best {_fmt_mt(prev['total'])} MT in {prev['period']})",
        })
    return out


def best_month_records(month: str) -> list:
    """Page 3's monthly-record lines for `month`, for other reports (CMD
    Monthly Activity Report) that must show the same highlights."""
    conn = dbengine.connect()
    cur = conn.cursor()
    try:
        return _month_records(_monthly_totals(cur, month), month)
    finally:
        conn.close()


def generate_page3_highlights(month: str) -> list:
    dt = _dt.datetime.strptime(month, "%Y-%m")
    mon_num  = dt.month
    fy_start = _fy_start_of(month)
    qnum     = _QNUM_OF_MONTH[mon_num]
    hnum     = 1 if 4 <= mon_num <= 9 else 2
    is_q_end  = mon_num in (6, 9, 12, 3)
    is_h_end  = mon_num in (9, 3)
    is_fy_end = mon_num == 3

    item_names = [n for n, _ in _ITEMS]
    display_of = dict(_ITEMS)

    conn = dbengine.connect()
    cur = conn.cursor()
    try:
        monthly = _monthly_totals(cur, month)

        # candidates: list of {tier, headline, line}, one per item/period record.
        candidates = []

        # ── Monthly record check ────────────────────────────────────────────
        for r in _month_records(monthly, month):
            if r['ever']:
                tier, headline = _TIER_MONTH_EVER, "SAIL achieved best ever month production for following"
            else:
                tier, headline = _TIER_MONTH_SAME, f"SAIL achieved best {_MON_FULL[mon_num]} production for following"
            candidates.append({'tier': tier, 'headline': headline, 'line': r['line']})

        def period_totals(n_months_required, key_fn):
            """Groups monthly[item] into buckets keyed by key_fn(report_month)
            (None = excluded), keeping only buckets with a complete set of
            n_months_required distinct months."""
            out = {}
            for item in item_names:
                buckets = {}
                for rm, total in monthly[item].items():
                    key = key_fn(rm)
                    if key is None:
                        continue
                    b = buckets.setdefault(key, {'total': 0.0, 'months': set()})
                    b['total'] += total
                    b['months'].add(rm)
                out[item] = {k: v['total'] for k, v in buckets.items()
                              if len(v['months']) == n_months_required}
            return out

        def period_candidates(data, current_key, tier, headline, prev_label_of, skip=()):
            """Adds a line per item whose best bucket is current_key; returns
            those items."""
            found = set()
            for item in item_names:
                if item in skip:
                    continue
                rows = sorted(({'key': k, 'total': t} for k, t in data[item].items()),
                               key=lambda r: r['total'], reverse=True)
                if not rows or rows[0]['key'] != current_key or len(rows) < 2:
                    continue
                candidates.append({
                    'tier': tier, 'headline': headline,
                    'line': f"{display_of[item]} :: {_fmt_mt(rows[0]['total'])} MT "
                            f"(Previous best {_fmt_mt(rows[1]['total'])} MT in {prev_label_of(rows[1]['key'])})",
                })
                found.add(item)
            return found

        if is_q_end:
            def any_qkey(rm):
                return (_fy_start_of(rm), _QNUM_OF_MONTH[int(rm[5:7])])

            def q_label(key):
                return f"{_Q_LABELS[key[1]]} {_fy_label(key[0])}"

            # Best of all quarters first; the rest compete with the same
            # quarter of other years only (as the monthly records do).
            this_q = (fy_start, qnum)
            quarters = period_totals(3, any_qkey)
            ever = period_candidates(
                quarters, this_q, _TIER_QUARTER_EVER,
                "SAIL achieved best ever quarterly production for following", q_label)
            same_q = {item: {k: t for k, t in d.items() if k[1] == qnum} for item, d in quarters.items()}
            period_candidates(
                same_q, this_q, _TIER_QUARTER,
                f"SAIL achieved best {q_label(this_q)} production for following", q_label, skip=ever)

        if is_h_end:
            def hkey(rm):
                m = int(rm[5:7])
                this_hnum = 1 if 4 <= m <= 9 else 2
                return _fy_start_of(rm) if this_hnum == hnum else None
            period_candidates(
                period_totals(6, hkey), fy_start, _TIER_HALF,
                f"SAIL achieved best {_H_LABELS[hnum]} {_fy_label(fy_start)} production for following",
                lambda fy: f"{_H_LABELS[hnum]} {_fy_label(fy)}")

        if is_fy_end:
            period_candidates(
                period_totals(12, _fy_start_of), fy_start, _TIER_ANNUAL,
                f"SAIL achieved best {_fy_label(fy_start)} production for following",
                lambda fy: _fy_label(fy))

        # Group into whole sections (tier + headline) — "best fit all
        # sections" means a section that applies this month shows ALL of its
        # qualifying items, never just a slice of them.
        sections = {}
        order = []
        for c in candidates:
            key = (c['tier'], c['headline'])
            if key not in sections:
                sections[key] = []
                order.append(key)
            sections[key].append(c['line'])
        order.sort(key=lambda k: k[0])  # tier ascending = priority order

        # Fit as many whole sections as the line budget allows, highest
        # priority first. A section that doesn't fit is skipped (not a hard
        # stop) so a smaller lower-priority section can still use whatever
        # room is left — e.g. an annual section can leave enough space for
        # quarterly even though the (larger) monthly/half-yearly sections in
        # between didn't fit. The first (highest-priority) section is always
        # kept even if it alone exceeds the budget — better to run slightly
        # over than to show nothing.
        lines = []
        total = 0
        for tier, headline in order:
            section_lines = sections[(tier, headline)]
            cost = 1 + len(section_lines)  # headline + its bullet lines
            if lines and total + cost > MAX_HIGHLIGHT_LINES:
                continue
            lines.append(f"{headline}:-")
            lines.extend(section_lines)
            total += cost
        return lines
    finally:
        conn.close()
