"""
PDF extractor for the Rail Movement Cell's monthly "Despatch Summary Report"
(sample: Report_format/Miscellaneous/Despatch Summary Report 2026-10.pdf,
"REPORT AS ON 1.11.2026"), feeding api_rake_despatch.py and the Reports >
Rail Logistics page. Never writes to the DB itself.

Pages used (found by title, not position):
  - DESPATCH SUMMARY REPORT (page 1): per plant, the month's rakes (CUMM.)
    and plan rakes/day for iron & steel (BSP also its DMT part) and for
    slag / coke / sinter; slab despatch between plants. The day-of-report
    columns (empties, made over, under loading, forecast) are not kept.
  - MONTHWISE STEEL DESPATCH (INCLUDING EXPORT) SUMMARY (page 2): rakes per
    plant x wagon type x month of the FY, and export rakes per destination.
  - MONTHWISE STEEL DESPATCH SUMMARY DURING ... (page 5): total rakes per
    plant per month for seven FYs.
The date-wise empty-received / loading pages (3-4) are not read.

Layout: every table is a printed grid whose cell text pdfplumber returns as
words with coordinates. A value is placed by its row label (nearest label
vertically; some rows print their numbers a point or two off the label's
line) and by its column header's x position. Only plant rows are returned;
the PDF's own SAIL rows and TOTAL rows are kept as `printed_*` so
`checks` can report where the PDF disagrees with itself (the 2026-10 file's
page 2 and page 5 differ for May 2026, for instance).
"""
import re
from datetime import date, timedelta

import pdfplumber

PLANTS = ["BSP", "DSP", "RSP", "BSL", "ISP"]
_ALL = PLANTS + ["SAIL"]
_MONTHS = ["APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC", "JAN", "FEB", "MAR"]
_NUM = re.compile(r"^-?\d+(?:\.\d+)?$")
_FY = re.compile(r"^(\d{4})-(\d{2})$")

# Page 1 commodities, stored per plant in rake_despatch_month. IRON_STEEL is
# the main table; IRON_STEEL_DMT is BSP's DMT part of it (printed under the
# main figure, no plan); SLAG / COKE / SINTER are the by-product table.
COMMODITIES = ["IRON_STEEL", "IRON_STEEL_DMT", "SLAG", "COKE", "SINTER"]
_BYPRODUCTS = ["SLAG", "COKE", "SINTER"]
# Main-table column headings (one distinctive word each); a number belongs to
# the heading whose centre is nearest. Only "plan" and "cumm" are kept.
_P1_MAIN_HDRS = {"AVG./DAY": "plan", "RECEIVED": "empties", "MADE": "made_over", "CUMM.": "cumm",
                 "AVERAGE": "avg", "DIFFERENCE": "diff", "AFTER": "after_00", "U/LOADING": "under_loading",
                 "FORECAST": "forecast"}
# By-product table headings, repeated once per commodity left to right.
_P1_BY_HDRS = {"AVG/DAY": "plan", "DT.": "on_date", "CUMM.": "cumm", "AVG.": "avg"}


def _num(text):
    return float(text) if _NUM.match(text) else None


def _int_or_float(v):
    return int(v) if v is not None and float(v).is_integer() else v


def _words(page):
    return page.extract_words(keep_blank_chars=False, use_text_flow=False)


def _lines(words, tol=2.5):
    """Words grouped into printed lines (tops within tol), top to bottom,
    each line's words left to right."""
    out = []
    for w in sorted(words, key=lambda w: (w["top"], w["x0"])):
        if out and abs(w["top"] - out[-1][0]) <= tol:
            out[-1][1].append(w)
        else:
            out.append([w["top"], [w]])
    return [(top, sorted(ws, key=lambda w: w["x0"])) for top, ws in out]


def _text(page):
    return " ".join(w["text"] for w in _words(page)).upper()


def _find_pages(pdf):
    found = {}
    for i, page in enumerate(pdf.pages):
        t = _text(page)
        if "DESPATCH SUMMARY REPORT" in t and "IRON & STEEL" in t and "p1" not in found:
            found["p1"] = page
        elif "(INCLUDING EXPORT)" in t and "p2" not in found:
            found["p2"] = page
        elif "MONTHWISE STEEL DESPATCH SUMMARY DURING" in t and "p5" not in found:
            found["p5"] = page
    missing = [k for k in ("p1", "p2", "p5") if k not in found]
    if missing:
        names = {"p1": "Despatch Summary Report (page 1)",
                 "p2": "Monthwise Steel Despatch (Including Export) Summary (page 2)",
                 "p5": "Monthwise Steel Despatch Summary During ... (page 5)"}
        raise ValueError("Not a Despatch Summary Report, or a page is missing: "
                         + ", ".join(names[k] for k in missing))
    return found


def _as_on(page):
    """'REPORT AS ON 1 . 11. 2026' -> date(2026, 11, 1)."""
    for _top, ws in _lines(_words(page)):
        texts = [w["text"] for w in ws]
        if len(texts) >= 3 and texts[:3] == ["REPORT", "AS", "ON"]:
            digits = re.findall(r"\d+", " ".join(texts[3:]))
            if len(digits) >= 3:
                d, m, y = int(digits[0]), int(digits[1]), int(digits[2])
                if not 1 <= d <= 31:
                    raise ValueError(f"Bad 'REPORT AS ON' day {d} on page 1.")
                # A day past month end (the Nov-2026 report printed
                # '31 . 11. 2026') rolls over: 31.11 -> 1.12, as a normal
                # month-end report would say.
                return date(y, m, 1) + timedelta(days=d - 1)
    raise ValueError("Could not read the 'REPORT AS ON' date on page 1.")


def _fy_months(fy_start):
    return [f"{fy_start + (i >= 9):04d}-{(i + 3) % 12 + 1:02d}" for i in range(12)]


def _col(x0, cols):
    for name, lo, hi in cols:
        if lo <= x0 < hi:
            return name
    return None


def _nearest(top, anchors, limit):
    """The anchor whose top is closest to `top`, if within limit."""
    best = min(anchors, key=lambda a: abs(a["top"] - top), default=None)
    return best if best is not None and abs(best["top"] - top) <= limit else None


# ── page 1 ───────────────────────────────────────────────────────────────────

def _page1(page):
    words = _words(page)
    labels = [w for w in words if w["text"] in _ALL and w["x0"] < 40]
    slag = next((w for w in words if w["text"] == "SLAG"), None)
    slab_hdr = next((w for w in words if w["text"] == "FROM"), None)
    split = slag["top"] if slag else 1e9
    main_end = slab_hdr["top"] if slab_hdr else split

    commodities, printed_sail = {}, {}

    def put(plant, commodity, field, value):
        target = printed_sail if plant == "SAIL" else commodities.setdefault(plant, {})
        target.setdefault(commodity, {"plan_per_day": None, "rakes": None})[field] = value

    def centre(w):
        return (w["x0"] + w["x1"]) / 2

    # Main table: a plant's cell values sit within its row band; BSP's CUMM.
    # cell carries a second, DMT figure below the main one. Columns come from
    # the headings (their x drifts between reports).
    main_labels = [w for w in labels if w["top"] < main_end]
    first_top = min((w["top"] for w in main_labels), default=main_end)
    hdrs = []
    for w in words:
        kind = _P1_MAIN_HDRS.get(w["text"].upper())
        if kind and w["top"] < first_top:
            hdrs.append((kind, centre(w)))
    hdrs = [h for h in hdrs if h[0] != "made_over"] + sorted(
        [h for h in hdrs if h[0] == "made_over"], key=lambda h: h[1])[:1]   # yesterday's MADE, not "MADE OVER AFTER"
    cells = {}
    for w in words:
        if w["top"] >= main_end or w["x0"] < 80 or _num(w["text"]) is None or not hdrs:
            continue
        lab = _nearest(w["top"], main_labels, 14)
        kind = min(hdrs, key=lambda h: abs(h[1] - centre(w)))[0]
        if lab and kind in ("plan", "cumm"):
            cells.setdefault((lab["text"], kind), []).append(w)
    for (plant, kind), ws in cells.items():
        ws.sort(key=lambda w: w["top"])
        v = _int_or_float(_num(ws[0]["text"]))
        put(plant, "IRON_STEEL", "plan_per_day" if kind == "plan" else "rakes", v)
        if kind == "cumm" and len(ws) > 1:
            put(plant, "IRON_STEEL_DMT", "rakes", _int_or_float(_num(ws[1]["text"])))

    # Slag / coke / sinter: one printed line per plant; the four headings
    # repeat per commodity, left to right.
    by_labels = [l for l in labels if l["top"] > split]
    by_top = min((l["top"] for l in by_labels), default=1e9)
    by_hdrs = {}
    for w in words:
        kind = _P1_BY_HDRS.get(w["text"].upper())
        if kind and split <= w["top"] < by_top:
            by_hdrs.setdefault(kind, []).append(centre(w))
    anchors = [(kind, _BYPRODUCTS[i], x) for kind, xs in by_hdrs.items() for i, x in enumerate(sorted(xs)[:3])]
    for w in words:
        if w["top"] <= split or w["x0"] < 80 or _num(w["text"]) is None or not anchors:
            continue
        lab = _nearest(w["top"], by_labels, 6)
        kind, commodity, _x = min(anchors, key=lambda a: abs(a[2] - centre(w)))
        if lab and kind in ("plan", "cumm"):
            put(lab["text"], commodity, "plan_per_day" if kind == "plan" else "rakes",
                _int_or_float(_num(w["text"])))

    # Slab despatch: "BSL RSP 3 7548.6" lines under the FROM/TO header.
    slab, note_lines = [], []
    lines = _lines(words)
    for top, ws in lines:
        if slab_hdr and slab_hdr["top"] < top < split:
            t = [w["text"] for w in ws]
            if len(t) >= 4 and t[0] in PLANTS and t[1] in PLANTS and _num(t[2]) is not None:
                slab.append({"from": t[0], "to": t[1], "rakes": int(float(t[2])),
                             "qty_mt": _num(t[3])})
    note_hdr = next((top for top, ws in lines if ws[0]["text"].upper() == "TODAY'S"), None)
    if note_hdr is not None:
        for top, ws in lines:
            if note_hdr < top < split:
                note_lines.append(" ".join(w["text"] for w in ws))
    return commodities, printed_sail, slab, " ".join(note_lines).strip() or None


# ── page 2 ───────────────────────────────────────────────────────────────────

def _page2(page, report_month):
    words = _words(page)
    title = next(w for w in words if _FY.match(w["text"]) and w["top"] < 60)
    fy_start = int(_FY.match(title["text"]).group(1))
    months = _fy_months(fy_start)
    hdr = {w["text"].upper(): w["x0"] for w in words if w["text"].upper() in _MONTHS and w["top"] < 80}
    exp_top = next(w["top"] for w in words if w["text"] == "EXPORT" and w["top"] > 100)

    def month_of(x0):
        best = min(hdr.items(), key=lambda kv: abs(kv[1] - x0))
        return months[_MONTHS.index(best[0])] if abs(best[1] - x0) <= 12 else None

    # Despatch grid.
    grid = [w for w in words if 70 < w["top"] < exp_top - 15]
    # Type column sits between the plant names (x0 ~72) and APR (~136); its
    # labels are centred, so x0 drifts (Nov-2026 PDF: 100.7 for FOULAD).
    row_labels = [w for w in grid if 90 <= w["x0"] < 135 and re.match(r"^[A-Z./]+$", w["text"])
                  and w["text"] not in ("AVG./DAY",)]
    plant_labels = sorted([w for w in grid if w["x0"] < 100 and w["text"] in _ALL], key=lambda w: w["top"])
    values = {}
    for w in grid:
        if w["x0"] < 140 or _num(w["text"]) is None:
            continue
        lab = _nearest(w["top"], row_labels, 4)
        m = month_of(w["x0"])
        if lab and m:
            values.setdefault(id(lab), {})[m] = _int_or_float(_num(w["text"]))

    groups, cur = [], []
    for lab in sorted(row_labels, key=lambda w: w["top"]):
        cur.append(lab)
        if lab["text"] == "TOTAL":
            groups.append(cur)
            cur = []
    if len(groups) != len(plant_labels):
        raise ValueError(f"Page 2: found {len(groups)} plant blocks but {len(plant_labels)} plant names.")

    types, printed_totals = {}, {}
    for plant_w, group in zip(plant_labels, groups):
        plant = plant_w["text"]
        for lab in group:
            row = values.get(id(lab), {})
            if lab["text"] == "TOTAL":
                printed_totals[plant] = {m: v for m, v in row.items() if m <= report_month}
                continue
            if plant == "SAIL":
                for m, v in row.items():
                    if m <= report_month:
                        printed_totals.setdefault("SAIL_TYPES", {}).setdefault(m, {})[_wagon(lab["text"])] = v
                continue
            for m, v in row.items():
                if m <= report_month:
                    types.setdefault(m, {}).setdefault(plant, {})[_wagon(lab["text"])] = int(v)

    export, printed_export = _export(words, exp_top)
    return fy_start, types, printed_totals, export, printed_export


def _wagon(label):
    # The PDF spells CONCOR (container rakes) as CONCORD.
    return "CONCOR" if label == "CONCORD" else label


def _export(words, exp_top):
    """Export programme vs actual per destination x plant."""
    hdr_line = [w for w in words if w["text"] in ("PROG", "ACTUAL") and w["top"] > exp_top]
    plant_hdr = sorted([w for w in words if w["text"] in _ALL and exp_top < w["top"] < exp_top + 20],
                       key=lambda w: w["x0"])
    cols = []  # (plant, field, x0)
    progs = sorted([w for w in hdr_line if w["text"] == "PROG"], key=lambda w: w["x0"])
    acts = sorted([w for w in hdr_line if w["text"] == "ACTUAL"], key=lambda w: w["x0"])
    for plant_w, p, a in zip(plant_hdr, progs, acts):
        cols += [(plant_w["text"], "prog", p["x0"]), (plant_w["text"], "actual", a["x0"])]
    hdr_top = max(w["top"] for w in hdr_line)

    body = [w for w in words if w["top"] > hdr_top + 4]
    # A destination label: the words left of the figures on one line.
    label_lines = []
    for top, ws in _lines([w for w in body if w["x0"] < 180]):
        label_lines.append({"top": top, "text": " ".join(w["text"] for w in ws)})
    figures = {}
    for w in body:
        if w["x0"] < 190 or _num(w["text"]) is None:
            continue
        lab = _nearest(w["top"], label_lines, 4)
        col = min(cols, key=lambda c: abs(c[2] - w["x0"]))
        if lab and abs(col[2] - w["x0"]) <= 15:
            figures.setdefault(lab["text"], {}).setdefault(col[0], {})[col[1]] = _num(w["text"])

    export, printed, group, order = [], {}, "NEPAL", 0
    for lab in label_lines:
        name = lab["text"]
        row = figures.get(name, {})
        if name.upper().startswith(("TOTAL", "GRAND")):
            printed[name.upper()] = row
            if name.upper() == "TOTAL NEPAL":
                group = "PORT"
            continue
        order += 1
        for plant in PLANTS:
            cell = row.get(plant, {})
            export.append({"destination": name, "group": group, "sort_order": order, "plant": plant,
                           "prog": cell.get("prog"), "actual": cell.get("actual")})
        printed[name.upper()] = row
    return export, printed


# ── page 5 ───────────────────────────────────────────────────────────────────

def _page5(page, report_month):
    words = _words(page)
    hdr = {w["text"].upper(): w["x0"] for w in words if w["text"].upper() in _MONTHS and w["top"] < 80}
    cumm_hdr = next(w for w in words if w["text"].upper().startswith("CUMM"))
    # Columns are placed from the header words, not fixed x: the table's left
    # edge moves between reports (Nov-2026 PDF sits ~60pt right of earlier).
    type_x = next(w["x0"] for w in words if w["text"].upper() == "TYPE" and w["top"] < 80)
    apr_x = hdr["APR"]
    years = [w for w in words if _FY.match(w["text"]) and type_x - 15 < w["x0"] < apr_x - 5 and w["top"] > 75]
    plant_labels = sorted([w for w in words if w["text"] in _ALL and w["x0"] < type_x and w["top"] > 75],
                          key=lambda w: w["top"])

    rows = {}
    for w in words:
        if w["x0"] < apr_x - 15 or w["top"] < 75 or _num(w["text"]) is None:
            continue
        lab = _nearest(w["top"], years, 5)
        if lab is None:
            continue
        if abs(w["x0"] - cumm_hdr["x0"]) <= 12:
            rows.setdefault(id(lab), {})["CUMM"] = _int_or_float(_num(w["text"]))
            continue
        name, hx = min(hdr.items(), key=lambda kv: abs(kv[1] - w["x0"]))
        if abs(hx - w["x0"]) <= 14:
            rows.setdefault(id(lab), {})[name] = _int_or_float(_num(w["text"]))

    years.sort(key=lambda w: w["top"])
    newest = years[0]["text"]
    blocks, cur = [], []
    for y in years:
        if y["text"] == newest and cur:
            blocks.append(cur)
            cur = []
        cur.append(y)
    blocks.append(cur)
    if len(blocks) != len(plant_labels):
        raise ValueError(f"Page 5: found {len(blocks)} plant blocks but {len(plant_labels)} plant names.")

    history, printed_sail, printed_cumm = {}, {}, {}
    for plant_w, block in zip(plant_labels, blocks):
        plant = plant_w["text"]
        for y in block:
            months = _fy_months(int(_FY.match(y["text"]).group(1)))
            row = rows.get(id(y), {})
            printed_cumm[(plant, y["text"])] = row.get("CUMM")
            for i, name in enumerate(_MONTHS):
                v = row.get(name)
                if v is None or months[i] > report_month:
                    continue
                if plant == "SAIL":
                    printed_sail[months[i]] = int(v)
                else:
                    history.setdefault(months[i], {})[plant] = int(v)
    return history, printed_sail, printed_cumm


# ── checks ───────────────────────────────────────────────────────────────────

def _checks(commodities, printed_p1_sail, types, printed_totals, history, printed_hist_sail,
            printed_cumm, export, printed_export, report_month):
    out = []

    def close(a, b, tol=0.011):
        return a is None or b is None or abs(float(a) - float(b)) <= tol

    for commodity, fields in printed_p1_sail.items():
        for field, v in fields.items():
            s = sum((commodities.get(p, {}).get(commodity) or {}).get(field) or 0 for p in PLANTS)
            if not close(s, v, 0.02):
                what = "plan/day" if field == "plan_per_day" else "rakes"
                out.append(f"Page 1: SAIL {commodity} {what} is printed as {v} but the plants add up to {round(s, 2)}.")

    for m in sorted(types):
        sail_sum = 0
        for p in PLANTS:
            s = sum((types[m].get(p) or {}).values())
            sail_sum += s
            printed = printed_totals.get(p, {}).get(m)
            if printed is not None and printed != s:
                out.append(f"Page 2: {p} {m} wagon types add up to {s} but TOTAL is printed as {printed}.")
            h = history.get(m, {}).get(p)
            if h is not None and h != s:
                out.append(f"{p} {m}: page 2 shows {s} rakes but page 5 shows {h}.")
        printed = printed_totals.get("SAIL", {}).get(m)
        if printed is not None and printed != sail_sum:
            out.append(f"Page 2: SAIL {m} TOTAL is printed as {printed} but the plants add up to {sail_sum}.")
        h = printed_hist_sail.get(m)
        if h is not None and h != sail_sum:
            out.append(f"SAIL {m}: page 2 shows {sail_sum} rakes but page 5 shows {h}.")

    # The report month's iron & steel rakes, three ways: page 1 CUMM., page 2
    # (wagon types summed) and page 5.
    for p in PLANTS:
        c = (commodities.get(p, {}).get("IRON_STEEL") or {}).get("rakes")
        t = sum((types.get(report_month, {}).get(p) or {}).values()) if report_month in types else None
        h = history.get(report_month, {}).get(p)
        if len({v for v in (c, t, h) if v is not None}) > 1:
            out.append(f"{p} {report_month} iron & steel rakes: page 1 {c}, page 2 {t}, page 5 {h}.")

    for (plant, fy), printed in printed_cumm.items():
        months = _fy_months(int(fy[:4]))
        if plant == "SAIL":
            s = sum(printed_hist_sail.get(m, 0) for m in months)
        else:
            s = sum(history.get(m, {}).get(plant, 0) for m in months)
        if printed is not None and printed != s:
            out.append(f"Page 5: {plant} {fy} CUMM is printed as {printed} but its months add up to {s}.")

    for name, row in printed_export.items():
        if not name.startswith(("TOTAL", "GRAND")):
            continue
        group = {"TOTAL NEPAL": "NEPAL", "TOTAL PORT": "PORT"}.get(name)
        for p in PLANTS:
            for field in ("prog", "actual"):
                s = sum(e[field] or 0 for e in export if e["plant"] == p and (group is None or e["group"] == group))
                v = row.get(p, {}).get(field)
                if not close(s, v):
                    out.append(f"Page 2 export: {name} {p} {field} is printed as {v} but the destinations add up to {s}.")
    return out


# ── entry point ──────────────────────────────────────────────────────────────

def extract(path: str) -> dict:
    """-> {as_on, report_month, fy, commodities, slab, slab_note, types,
    history, export, checks}. commodities: {plant: {commodity: {plan_per_day,
    rakes}}} from page 1 (see COMMODITIES). report_month is the month the file closes: the day
    before its "as on" date (a 1.11.2026 file closes October 2026)."""
    with pdfplumber.open(path) as pdf:
        pages = _find_pages(pdf)
        as_on = _as_on(pages["p1"])
        report_month = (as_on - timedelta(days=1)).strftime("%Y-%m")
        commodities, printed_p1_sail, slab, slab_note = _page1(pages["p1"])
        fy_start, types, printed_totals, export, printed_export = _page2(pages["p2"], report_month)
        history, printed_hist_sail, printed_cumm = _page5(pages["p5"], report_month)

    checks = _checks(commodities, printed_p1_sail, types, printed_totals, history, printed_hist_sail,
                     printed_cumm, export, printed_export, report_month)
    return {
        "as_on": as_on.isoformat(),
        "report_month": report_month,
        "fy": f"{fy_start}-{(fy_start + 1) % 100:02d}",
        "commodities": commodities,
        "slab": slab,
        "slab_note": slab_note,
        "types": types,
        "history": history,
        "export": export,
        "checks": checks,
    }
