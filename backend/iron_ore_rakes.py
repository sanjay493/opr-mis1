"""
Iron ore rakes loaded at the mines — the Rail Logistics page "Iron Ore Rake
Loading from Mines" (40.07, page_rail_logistics.py) and the OGOM / JGOM rows
of Monthly Rail Loading (40.05, rail_loading.py).

The source is the mines' rake record (u_rakes_rmg.csv: id, unit, rpt_date,
rake_no, dest, type, l_wg, f_wg), uploaded on Data Entry > Uploads
(api_iron_ore_rakes.py), or typed month by month on Data Entry > Reference
& Records > Iron Ore Rakes from Mines (manual_rows, with a destination on each row). It is kept as total
rakes summed by month, mine, wagon type and destination in iron_ore_rake
(repo.rake); only months the file holds whole are stored (monthly_rows).

One line is one rake whatever its destination (plants, OTH, and the
P-prefixed pellet-fines rakes to conversion agents). A line with no wagons
at all (l_wg and f_wg both blank or 0) is left out. CGOM up to
CGOM_IN_RAKES_UPTO is different: the record is one line a day under the mine
code CGOM_TOTAL_MINE, with l_wg + f_wg already the number of rakes CGOM
loaded that day.
The CGOM mines' own rake-by-rake lines start a month before that date; up to
it they are the same rakes again and are left out.

This module holds the mine groups and wagon-type names (not in the
database, as rail_loading.py's items), reads the file, and builds the page.
"""
import calendar
import csv
import datetime
import io

import rake_despatch_report as rdr
from rake_despatch_report import fy_label, fy_months, fy_start_year, mlabel, shift_year
from repo import rake as rrake

# Mine (the file's `unit`) -> mines group. EGOM = OGOM + JGOM.
MINE_GROUP = {
    "BOL": "OGOM", "BAR": "OGOM", "KAL": "OGOM", "TAL": "OGOM",
    "KRB": "JGOM", "MBR": "JGOM", "GUA": "JGOM", "MPR": "JGOM",
    "BGM": "CGOM", "DAL": "CGOM", "RAJ": "CGOM", "ROW": "CGOM",
}
# Wagon code (the file's `type`) -> printed name; BX and EL print together.
WAGON_NAME = {
    "BS": "BOBSNM1", "BY": "BOYEL", "BX": "BOXN", "EL": "BOXN", "PR": "Private GPWIS",
    "GP": "SAIL BOXN GPWIS", "GS": "SAIL BOBSNM1 GPWIS",
}
# Destination (the file's `dest`) -> name on the entry form. P-prefixed are the
# pellet-fines rakes for that plant, sent to its conversion agent.
DEST_NAME = {
    "BSP": "Bhilai", "DSP": "Durgapur", "RSP": "Rourkela", "BSL": "Bokaro", "ISP": "IISCO",
    "PBSP": "Pellet fines – Bhilai", "PDSP": "Pellet fines – Durgapur", "PRSP": "Pellet fines – Rourkela",
    "PBSL": "Pellet fines – Bokaro", "PISP": "Pellet fines – IISCO", "OTH": "Others",
}
# The page's destination groups, in print order: the plants' own rakes, the
# pellet-fines rakes to their conversion agents (P + plant), and the rest (OTH).
PLANTS = ("BSP", "DSP", "RSP", "BSL", "ISP")
CAPTIVE, PELLET, SALES = "Captive", "Pellet conversion agent", "Sales"
DEST_GROUPS = [CAPTIVE, PELLET, SALES]


def dest_group(dest: str):
    """The destination group of a stored dest code; None for no destination."""
    if not dest:
        return None
    if dest in PLANTS:
        return CAPTIVE
    return PELLET if dest.startswith("P") and dest[1:] in PLANTS else SALES


CGOM_TOTAL_MINE = "BGM"            # not a mine: CGOM's day total, l_wg and f_wg in rakes
CGOM_IN_RAKES_UPTO = "2024-04-30"   # to this date CGOM is counted from CGOM_TOTAL_MINE's lines
GROUPS = ["EGOM", "CGOM"]       # the page's blocks
TOTAL = "Total"
ALL = GROUPS + [TOTAL]

_COLUMNS = ("id", "unit", "rpt_date", "rake_no", "dest", "type", "l_wg", "f_wg")
_MAX_EXAMPLES = 5


def read_file(data: bytes) -> str:
    """The uploaded file as text: UTF-8 (with or without BOM), else ANSI."""
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252")


def _num(text):
    text = (text or "").strip()
    return float(text) if text else None


def parse_csv(text: str, today: str = None) -> list:
    """The file's lines: [{id, rpt_date, report_month, mine_code, rake_no,
    dest, wagon_code, l_wg, f_wg}], codes upper-cased. The file is taken
    whole or not at all: any line that cannot be read, an id that repeats,
    a date after today, a negative count or a mine / wagon code this module
    does not know raises ValueError naming the lines (a rake must never
    drop out of its group unnoticed)."""
    today = today or datetime.date.today().isoformat()
    reader = csv.reader(io.StringIO(text.lstrip("﻿")))
    header = next(reader, None)
    names = [h.strip().lower() for h in header or []]
    if not any(names):
        raise ValueError("There are no rakes in the file.")
    missing = [c for c in _COLUMNS if c not in names]
    if missing:
        raise ValueError(f"The file has no column named {', '.join(missing)}; expected {', '.join(_COLUMNS)}.")
    at = {c: names.index(c) for c in _COLUMNS}

    rows, seen, problems = [], set(), {}

    def problem(kind, what):
        problems.setdefault(kind, []).append(what)

    for line_no, cells in enumerate(reader, start=2):
        if not any(c.strip() for c in cells):
            continue
        cells = cells + [""] * (len(names) - len(cells))
        v = {c: cells[at[c]].strip() for c in _COLUMNS}
        try:
            rake_id = int(v["id"])
        except ValueError:
            problem("id is not a number", f"line {line_no} ({v['id']!r})")
            continue
        if rake_id in seen:
            problem("id appears more than once", f"{rake_id} (line {line_no})")
            continue
        seen.add(rake_id)
        try:
            if len(v["rpt_date"]) != 10:
                raise ValueError
            date = datetime.date.fromisoformat(v["rpt_date"]).isoformat()
        except ValueError:
            problem("date is not YYYY-MM-DD", f"line {line_no} ({v['rpt_date']!r})")
            continue
        if date > today:
            problem("date is in the future", f"line {line_no} ({date})")
        mine, wagon = v["unit"].upper(), v["type"].upper()
        if mine not in MINE_GROUP:
            problem("unknown mine code", f"{mine or '(blank)'} (line {line_no})")
        if wagon not in WAGON_NAME:
            problem("unknown wagon type", f"{wagon or '(blank)'} (line {line_no})")
        try:
            l_wg, f_wg = _num(v["l_wg"]), _num(v["f_wg"])
        except ValueError:
            problem("wagon count is not a number", f"line {line_no}")
            continue
        if (l_wg or 0) < 0 or (f_wg or 0) < 0:
            problem("wagon count is negative", f"line {line_no}")
        rows.append({"id": rake_id, "rpt_date": date, "report_month": date[:7], "mine_code": mine,
                     "rake_no": v["rake_no"] or None, "dest": v["dest"].upper() or None, "wagon_code": wagon,
                     "l_wg": l_wg, "f_wg": f_wg})
    if problems:
        raise ValueError("The file was not loaded. " + " ".join(
            f"{kind[0].upper()}{kind[1:]}: {', '.join(found[:_MAX_EXAMPLES])}"
            + (f" and {len(found) - _MAX_EXAMPLES} more" if len(found) > _MAX_EXAMPLES else "") + "."
            for kind, found in problems.items()))
    if not rows:
        raise ValueError("There are no rakes in the file.")
    return rows


# ── lines -> monthly rows ────────────────────────────────────────────────────

def complete_through(last_date: str) -> str:
    """The last month a file holds whole, given the date of its latest
    line: that date's month when it is the month's last day, else the month
    before. An export taken on 4 November holds four days of November; they
    are not November's loading."""
    y, m, d = int(last_date[:4]), int(last_date[5:7]), int(last_date[8:10])
    if d < calendar.monthrange(y, m)[1]:
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    return f"{y:04d}-{m:02d}"


def monthly_rows(lines: list) -> dict:
    """parse_csv's lines summed to what iron_ore_rake stores: {rows:
    [{report_month, mine_code, wagon_code, dest, rakes}],
    months (the whole months the file has rakes for; a save replaces
    exactly these), not_stored (months the file holds only part of: it
    starts after their 1st or ends before their last day), skipped (rakes
    left out for having no wagons), first_date, last_date}. See the module
    docstring for what a line counts and the old CGOM lines. ValueError
    when the file holds no whole month."""
    first, last = min(r["rpt_date"] for r in lines), max(r["rpt_date"] for r in lines)
    lo, hi = first[:7], complete_through(last)
    if first[8:] != "01":
        y, m = int(lo[:4]), int(lo[5:])
        lo = f"{y + m // 12:04d}-{m % 12 + 1:02d}"
    sums, not_stored, skipped = {}, set(), 0
    for r in lines:
        if not lo <= r["report_month"] <= hi:
            not_stored.add(r["report_month"])
            continue
        lump, fines = r["l_wg"] or 0, r["f_wg"] or 0
        in_rakes = r["mine_code"] == CGOM_TOTAL_MINE
        if not in_rakes and MINE_GROUP[r["mine_code"]] == "CGOM" and r["rpt_date"] <= CGOM_IN_RAKES_UPTO:
            continue        # already in CGOM_TOTAL_MINE's total for the day
        if lump + fines <= 0:
            skipped += not in_rakes
            continue
        key = (r["report_month"], r["mine_code"], r["wagon_code"], r["dest"] or "")
        sums[key] = sums.get(key, 0.0) + (lump + fines if in_rakes else 1)
    if not sums:
        raise ValueError(f"The file was not loaded. It holds no whole month ({first} to {last}): a month is saved"
                         " only when the file runs from its 1st to its last day.")
    return {"rows": [{"report_month": m, "mine_code": mine, "wagon_code": w, "dest": d, "rakes": n}
                     for (m, mine, w, d), n in sorted(sums.items())],
            "months": sorted({k[0] for k in sums}), "not_stored": sorted(not_stored), "skipped": skipped,
            "first_date": first, "last_date": last}


# ── manual entry (Data Entry > Reference & Records > Iron Ore Rakes) ─────────

def manual_rows(month: str, entries: list) -> list:
    """Typed rows [{mine_code, wagon_code, dest, rakes}] for one month -> what
    save_iron_ore_rakes stores. Rows with blank or 0 rakes are dropped.
    ValueError on an unknown or missing code (destination included), a
    repeated mine + wagon + destination, a count that is not a number of 0
    or more, or nothing left to save."""
    out, seen = [], set()
    for e in entries:
        mine, wagon = str(e.get("mine_code") or "").upper(), str(e.get("wagon_code") or "").upper()
        dest = str(e.get("dest") or "").upper()
        if mine not in MINE_GROUP:
            raise ValueError(f"Unknown mine: {mine or '(blank)'}")
        if wagon not in WAGON_NAME:
            raise ValueError(f"Unknown wagon type: {wagon or '(blank)'}")
        if dest not in DEST_NAME:
            raise ValueError(f"{mine} {wagon}: " + (f"unknown destination {dest}" if dest else "choose a destination"))
        if (mine, wagon, dest) in seen:
            raise ValueError(f"{mine} {WAGON_NAME[wagon]} ({wagon}) to {dest} is entered twice")
        seen.add((mine, wagon, dest))
        v = e.get("rakes")
        v = 0 if v is None or v == "" else v
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0:
            raise ValueError(f"{mine} {wagon}: enter a number of rakes, 0 or more")
        if v:
            out.append({"report_month": month, "mine_code": mine, "wagon_code": wagon, "dest": dest, "rakes": float(v)})
    if not out:
        raise ValueError("There are no rakes to save.")
    return out


# ── counts -> groups, wagon names, report ────────────────────────────────────

def whole(rakes):
    """A stored rake total as printed: 2 decimals, an int when it is whole
    (every rake adds exactly 1)."""
    n = round(rakes, 2)
    return int(n) if n == int(n) else n


def stored_counts(first_month: str, last_month: str) -> list:
    """repo.rake.iron_ore_rake_counts for first_month..last_month. Every
    figure printed from the rakes comes through here."""
    return [dict(c, rakes=whole(c["rakes"])) for c in rrake.iron_ore_rake_counts(first_month, last_month)]


def _page_group(mine_code: str) -> str:
    group = MINE_GROUP[mine_code]
    return "CGOM" if group == "CGOM" else "EGOM"


def type_rows(counts: list) -> list:
    """repo counts ([{report_month, mine_code, wagon_code, rakes}]) summed to
    the page's groups and printed wagon names, in the row shape
    rake_despatch_report.wagon_mix takes: [{report_month, plant_code: group,
    wagon_type: name, rakes}]."""
    out = {}
    for c in counts:
        key = (c["report_month"], _page_group(c["mine_code"]), WAGON_NAME[c["wagon_code"]])
        out[key] = out.get(key, 0) + c["rakes"]
    return [{"report_month": m, "plant_code": g, "wagon_type": t, "rakes": n} for (m, g, t), n in sorted(out.items())]


def group_totals(counts: list) -> dict:
    """{month: {OGOM, JGOM, EGOM, CGOM, Total}} for the months that have rakes."""
    out = {}
    for c in counts:
        row = out.setdefault(c["report_month"], {"OGOM": 0, "JGOM": 0, "EGOM": 0, "CGOM": 0, TOTAL: 0})
        group = MINE_GROUP[c["mine_code"]]
        row[group] += c["rakes"]
        row[TOTAL] += c["rakes"]
        if group != "CGOM":
            row["EGOM"] += c["rakes"]
    return out


def _vs(now, before) -> str:
    return "" if not before else f" ({(now - before) / before * 100:+.1f}%"


def key_points(month: str, upto: str, totals: dict, mix: dict) -> list:
    """Up to three plain sentences: the report month against the same month
    last year (only when the month itself has rakes), the FY to date (the
    months up to `upto`, the last one that has rakes) against the same
    months of last FY, and the biggest wagon-mix move of 2 points or more."""
    pts = []
    now = totals.get(month)
    if now:
        ly_month = shift_year(month, -1)
        ly = totals.get(ly_month, {})
        egom, cgom = _vs(now["EGOM"], ly.get("EGOM")), _vs(now["CGOM"], ly.get("CGOM"))
        pts.append(f"Iron ore loading from mines in {mlabel(month)}: EGOM {now['EGOM']} rakes"
                   + (f"{egom} vs {mlabel(ly_month)})" if egom else "")
                   + f", CGOM {now['CGOM']} rakes" + (f"{cgom})" if cgom else "") + ".")
    fytd = [m for m in fy_months(fy_start_year(month)) if m <= upto]
    loaded = sum(totals.get(m, {}).get(TOTAL, 0) for m in fytd)
    before = sum(totals.get(shift_year(m, -1), {}).get(TOTAL, 0) for m in fytd)
    if loaded and before:
        change = (loaded - before) / before * 100
        pts.append(f"FY to date{'' if upto == month else f' (to {mlabel(upto)})'} the mines loaded {loaded} iron ore"
                   f" rakes, {abs(change):.1f}% {'ahead of' if change >= 0 else 'behind'} the same period last year"
                   f" ({before}).")
    whole = next((p for p in mix["plants"] if p["plant"] == TOTAL), None)
    shift = whole and whole["biggest_shift"]
    if shift and abs(shift["shift_pp"]) >= 2:
        pts.append(f"Wagon mix ({mix['label']}): {shift['type']} share {'up' if shift['shift_pp'] > 0 else 'down'} "
                   f"{abs(shift['shift_pp']):.1f} points to {shift['share_now']:.1f}%.")
    return pts


def coverage_note(counts: list, first_month: str):
    """A sentence naming the mines whose first rake in `counts` is later
    than first_month (the start of the trend), or None: the record does not
    hold every mine from its first year, and the groups' earlier figures
    leave those mines out."""
    first = {}
    for c in counts:
        # CGOM as one: its early months are a group total (CGOM_TOTAL_MINE), not mine by mine
        name = "CGOM" if MINE_GROUP[c["mine_code"]] == "CGOM" else c["mine_code"]
        if name not in first or c["report_month"] < first[name]:
            first[name] = c["report_month"]
    late = sorted((m, mine) for mine, m in first.items() if m > first_month)
    if not late:
        return None
    return ("In the record from: " + ", ".join(f"{mine} {mlabel(m)}" for m, mine in late)
            + ". Figures before those months leave these mines out.")


def dest_trend(month: str, counts: list) -> dict:
    """Rakes by destination group, month by month, for the report month's FY
    and the one before: {group: [{fy, months: [rakes | None] x 12}]}, current
    FY first (rake_despatch_report.trend's shape). `counts` are
    repo.rake.iron_ore_rake_dest_counts from the last FY's April to `month`.
    A month the record does not hold, or after the report month, is None; a
    month it holds with no rakes to a group is 0.
    shortcut: rakes stored with no destination are left out of every group
    (none from Apr 2025 on); fill dest in iron_ore_rake if older FYs are shown."""
    start = fy_start_year(month)
    held = {c["report_month"] for c in counts}
    sums = {}
    for c in counts:
        g = dest_group(c["dest"])
        if g:
            sums[(g, c["report_month"])] = sums.get((g, c["report_month"]), 0) + c["rakes"]
    return {g: [{"fy": fy_label(y), "months": [whole(sums.get((g, m), 0)) if m in held and m <= month else None
                                                for m in fy_months(y)]}
                for y in (start, start - 1)]
            for g in DEST_GROUPS}


def build_report(month: str) -> dict:
    """Everything page 40.07 prints for `month`, from the stored rakes:
    {available, fy, fy_months, month_label, key_points, trend, wagon_mix,
    types, dest_trend, coverage_note}. dest_trend is dest_trend's. trend and wagon_mix are rake_despatch_report's own shapes with
    the mines groups (and Total) where it has plants (and SAIL); types is
    {group: {wagon name: {month: rakes}}} for the report month's FY.
    Months after the report month are never shown; a report month the record
    does not hold yet (file not uploaded, or uploaded part-way through the
    month: only whole months are stored) prints blank and the mix and
    FY-to-date stop at the last month that has rakes."""
    start = fy_start_year(month)
    months = fy_months(start)
    out = {"available": False, "fy": fy_label(start), "fy_months": months, "month_label": mlabel(month)}
    first_month = fy_months(start - rdr.HISTORY_FYS + 1)[0]
    counts = stored_counts(first_month, month)
    totals = group_totals(counts)
    with_rakes = [m for m in months if m <= month and m in totals]
    if not with_rakes:
        return out
    upto = with_rakes[-1]
    rows = type_rows(counts)
    mix = rdr.wagon_mix(upto, rows, groups=GROUPS, total_row=TOTAL)
    types = {}
    for r in rows:
        if r["report_month"] in months:
            types.setdefault(r["plant_code"], {}).setdefault(r["wagon_type"], {})[r["report_month"]] = r["rakes"]
    # A group with no rakes in a month prints no figure in the trend: the
    # record does not hold every mine from its first year, so that is "not
    # in the record", not a month without loading.
    shown = {m: {g: n for g, n in row.items() if n} for m, row in totals.items()}
    out.update(available=True, key_points=key_points(month, upto, totals, mix),
               trend=rdr.trend(month, shown, rows=ALL), wagon_mix=mix, types=types,
               dest_trend=dest_trend(month, rrake.iron_ore_rake_dest_counts(fy_months(start - 1)[0], month)),
               coverage_note=coverage_note(counts, first_month))
    return out
