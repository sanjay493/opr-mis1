"""The ABP planning tables (/reports/abp): one plant's plan, two versions
compared, and the BF, SMS and semis / coke balance summaries of the FY's
selected versions. Every report has one shape, which build_html, build_xlsx
and the web page (abp-plan/AbpSummary.js) all render:

  {"title", "file", "landscape", "notes": [str],
   "tables": [{"title", "head": [[{"t", "rs", "cs"}]], "dec": [decimals per
               column], "plan_from": first plan column or None,
               "rows": [{"cells": [number | str | None], "total": bool}]}]}

History is from the database: a year counts only when all 12 months are there,
or, for a furnace, when the plant's furnaces add up to its Hot Metal."""

import calendar
import io
from functools import lru_cache
from html import escape

import abp_plan as ap
import bf_report as bf
import data_version
from abp_mills import MILLS
from app_actual_trend import available_fys, fy_label, fy_months
from repo import misc as rmisc
from repo import production as rp
from repo import techno as rt
from repo.capacity import get_installed_capacity

N_PAST = 7
# (plant, shop) -> (production items, techno unit holding average_heat_weight)
SHOPS = {
    ("BSP", "SMS-2"): (["SMS-2"], "SMS-2"), ("BSP", "SMS-3"): (["SMS-3"], "SMS-3"),
    ("DSP", "SMS"): (["Total Crude Steel"], "SMS"),
    ("RSP", "SMS-1"): (["SMS-1 CCM-1", "SMS-1 Ingot"], "SMS-1"),
    ("RSP", "SMS-2"): (["SMS-2 CCM-1&2", "SMS-2 CCM-3", "SMS-2 CCM-4"], "SMS-2"),
    ("BSL", "SMS-1"): (["SMS-1 CCM-1", "SMS-1 Ingot"], "SMS-I"), ("BSL", "SMS-2"): (["SMS-2 CCM-1&2"], "SMS-II"),
    ("ISP", "SMS"): (["Total Crude Steel"], "SMS"),
}


def _short(fy):
    return f"{fy % 100:02d}-{(fy + 1) % 100:02d}"


def _mon(m):
    return f"{calendar.month_abbr[int(m[5:])]}'{m[2:4]}"


def _sum(vals):
    vals = [v for v in vals if v is not None]
    return sum(vals) if vals else None


def _all_sum(vals):
    """The sum, or None when any is missing (a plan total is never understated)."""
    vals = list(vals)
    return None if not vals or any(v is None for v in vals) else sum(vals)


def _best(pairs):
    """[value, period] of the highest (period, value); [None, ''] when none."""
    pairs = [(v, p) for p, v in pairs if v]
    return list(max(pairs, key=lambda x: x[0])) if pairs else [None, ""]


def _h(t, rs=1, cs=1):
    return {"t": t, "rs": rs, "cs": cs}


def _row(cells, total=False):
    return {"cells": cells, "total": total}


def _table(title, head, dec, rows, plan_from=None):
    return {"title": title, "head": head, "dec": dec, "rows": rows, "plan_from": plan_from}


def plan_fys():
    """(FYs to offer, newest first; the one to open): the FY after the latest
    with data, and any that has versions. Opens the newest with versions."""
    have = [int(f[:4]) for f in rmisc.abp_plan_fys()]
    data = available_fys()
    fys = sorted({*have, *([data[0] + 1] if data else [])}, reverse=True)
    return fys, (have or fys or [None])[0]


def _versions_note(fy, sel):
    used = [f"{p} {sel[p][0]['name']}" for p in ap.LAYOUT if p in sel]
    out = [f"Versions used: {', '.join(used)}."] if used else []
    missing = [p for p in ap.LAYOUT if p not in sel]
    if missing:
        out.append(f"No selected plan for FY {fy_label(fy)}, or a running furnace has no working volume: {', '.join(missing)}.")
    return out


def _facilities(fy, kind):
    """({plant: ap.facilities}, notes naming what the database lacks) for the
    `kind` of unit shown ("furnaces" / "shops")."""
    fac = {p: ap.facilities(p, fy) for p in ap.LAYOUT}
    total = "Hot Metal" if kind == "furnaces" else "Total Crude Steel"
    caps = [f"{p} {u}" for p, lay in ap.LAYOUT.items() for u in [*lay[kind], total] if fac[p]["capacity"][u] is None]
    notes = [f"No installed capacity for {', '.join(caps)}: enter it in {ap.CAPACITY_PAGE}."] if caps else []
    vols = [f"{p} {u}" for p, lay in ap.LAYOUT.items() for u in lay["furnaces"] if u not in fac[p]["wv"]]
    if vols and kind == "furnaces":
        notes.append(f"No working volume for {', '.join(vols)}: enter it in {ap.WV_PAGE}.")
    return fac, notes


# ── blast furnaces ───────────────────────────────────────────────────────────

class _Bf:
    """A plant's furnaces and shop from bf_report's loaded data."""

    def __init__(self, data, cfg):
        self.data, self.plant = data, cfg["plant"]
        self.lines = {f["unit"]: bf._Line(data, self.plant, f["unit"], f["production_items"]) for f in cfg["furnaces"]}
        self.shop = bf._Line(data, self.plant, cfg["shop_unit"] or "BF-5", [cfg["plan_item"]])

    def year(self, line, y):
        months = self.data.months[y]
        vals = [line.prod(m) for m in months]
        if all(v is not None for v in vals):
            return sum(vals)
        hm, each = self.shop.prod_fy(y), [ln.prod_fy(y) for ln in self.lines.values()]
        if hm and line is not self.shop and abs((_sum(each) or 0) - hm) <= hm * 0.01:
            return _sum(vals)
        return None

    def rate_year(self, line, y):
        return line.rate_fy(("bf_productivity",), y) or None if self.year(line, y) else None


def _last3(data):
    years = sorted(data.months)[-3:]
    return [m for y in years for m in data.months[y]]


def _bf_data(cur):
    cfg = bf.load_config()
    data = bf._Data(cfg, cur)
    return data, {p["plant"]: _Bf(data, p) for p in cfg["plants"]}


def bf_report(fy):
    cur = fy - 1
    data, plants = _bf_data(cur)
    sel = ap.selected(fy)
    fac, lacking = _facilities(fy, "furnaces")
    past = range(cur - N_PAST, cur)
    years = [y for y in sorted(data.months) if y < cur]
    keys = ("bf_productivity",)
    n_hist = 4 + N_PAST + 8 + 4

    def history(p, line):
        recent = _last3(data)
        return ([p.year(line, y) for y in past]
                + _best((_short(y), p.year(line, y)) for y in years)
                + _best((_short(y), p.rate_year(line, y)) for y in years)
                + _best((_mon(m), line.prod(m)) for m in recent)
                + _best((_mon(m), line.rate(keys, m)) for m in recent)
                + [_sum(line.plan(m) for m in data.months[cur]), line.plan_rate(keys),
                   line.prod_fy(cur), line.rate_fy(keys, cur)])

    rows, shops = [], []
    for name, lay in ap.LAYOUT.items():
        p, got = plants[name], sel.get(name)
        typed = {f["unit"]: f for f in got[0]["inputs"]["furnaces"]} if got else {}
        wv, cap = fac[name]["wv"], fac[name]["capacity"]
        calc = {f["unit"]: f for f in got[1]["furnaces"]} if got else {}
        for unit in lay["furnaces"]:
            f, c = typed.get(unit), calc.get(unit)
            plan = [f["cr_days"], f["sd_days"], c["available"], f["productivity"] or None, c["production"], c["tpd"],
                    f["remarks"]] if c else [None] * 6 + [""]
            rows.append(_row([name, unit, wv.get(unit), cap[unit], *history(p, p.lines[unit]), *plan]))
        res = got[1] if got else None
        plan = ([None, None, None, res["productivity"], res["hm"], res["hm_tpd"], "tpd on all days of the year"]
                if res else [None] * 6 + [""])
        shop = [name, "Shop", _all_sum(wv.get(u) for u in lay["furnaces"]), cap["Hot Metal"],
                *history(p, p.shop), *plan]
        shops.append(shop)
        if len(lay["furnaces"]) > 1:
            rows.append(_row(shop, True))

    sail_years = {y: _all_sum(p.year(p.shop, y) for p in plants.values()) for y in years}
    sail_months = [(_mon(m), _all_sum(p.shop.prod(m) for p in plants.values())) for m in _last3(data)]
    hm = _all_sum(s[n_hist + 4] for s in shops)
    res5 = [sel[p][1] for p in ap.LAYOUT if p in sel]
    sail = (["SAIL", "5 plants", _all_sum(s[2] for s in shops), _all_sum(s[3] for s in shops)]
            + [sail_years.get(y) for y in past] + _best((_short(y), v) for y, v in sail_years.items()) + [None, ""]
            + _best(sail_months) + [None, ""]
            + [_sum(s[n_hist - 4] for s in shops), None, _sum(s[n_hist - 2] for s in shops), None]
            + [None, None, None, hm * 1000 / sum(r["volume_days"] for r in res5) if hm else None, hm,
               hm * 1000 / ap.fy_days(fy) if hm else None, ""])
    rows.append(_row(sail, True))

    two = [_h("Prod"), _h("T/m³/day")]
    head = [
        [_h("Plant", 3), _h("BF", 3), _h("W.V. (m³)", 3), _h("Capacity", 3), *[_h(_short(y)) for y in past],
         _h(f"Best year since {_short(years[0])}", 1, 4), _h("Best month, last 3 years", 1, 4),
         _h(_short(cur), 1, 4), _h(f"{_short(fy)} plan", 1, 7)],
        [*[_h("Act", 2) for _ in past], _h("Production", 1, 2), _h("Productivity", 1, 2), _h("Production", 1, 2),
         _h("Productivity", 1, 2), _h("APP", 1, 2), _h("Actual to date", 1, 2), _h("CR days", 2), _h("S/d days", 2),
         _h("Avail. days", 2), _h("T/m³/day", 2), _h("Prod", 2), _h("tpd", 2), _h("Remarks", 2)],
        [*[x for _ in range(4) for x in (_h("Act"), _h("Period"))], *two, *two],
    ]
    dec = [0] * (4 + N_PAST) + [0, 0, 2, 0, 0, 0, 2, 0] + [0, 2, 0, 2] + [0, 0, 0, 2, 0, 0, 0]
    return {"title": f"Blast Furnaces of SAIL: ABP {fy_label(fy)}", "file": f"ABP_BF_Plan_{fy_label(fy)}",
            "landscape": True, "notes": [*_versions_note(fy, sel), *lacking],
            "tables": [_table("", head, dec, rows, n_hist)]}


# ── steel melting shops ──────────────────────────────────────────────────────

def _heat_weights(months):
    """{(plant, shop): [(month, month value, till-month value)]}."""
    blobs = rt.blobs(months, list(ap.LAYOUT), sorted({u for _, u in SHOPS.values()}))
    out = {}
    for (plant, shop), (_items, unit) in SHOPS.items():
        out[(plant, shop)] = [
            (m, *(bf._num(((blobs.get((m, plant, unit)) or {}).get(k) or {}).get("average_heat_weight"))
                  for k in ("month", "till_month"))) for m in months]
    return out


def sms_report(fy):
    cur = fy - 1
    sel = ap.selected(fy)
    fac, lacking = _facilities(fy, "shops")
    years = range(cur - 9, cur + 1)
    months = {y: fy_months(y) for y in years}
    every = [m for y in years for m in months[y]]
    items = sorted({i for its, _ in SHOPS.values() for i in its} | {"Total Crude Steel"})
    act = rp.values(every, list(ap.LAYOUT), items, "actual")
    app = rp.values(months[cur], list(ap.LAYOUT), items, "abp")
    weights = _heat_weights(every)

    def history(plant, its):
        def month(m):
            return _sum(act.get((m, plant, i)) for i in its)
        full = {y: _all_sum(month(m) for m in months[y]) for y in years if y < cur}
        return ([full[y] for y in range(cur - N_PAST, cur)] + _best((_short(y), v) for y, v in full.items()),
                _sum(app.get((m, plant, i)) for m in months[cur] for i in its), _sum(month(m) for m in months[cur]), full)

    rows, totals = [], []
    for name, lay in ap.LAYOUT.items():
        got = sel.get(name)
        typed = {s["unit"]: s for s in got[0]["inputs"]["shops"]} if got else {}
        cap = fac[name]["capacity"]
        calc = {s["unit"]: s for s in got[1]["shops"]} if got else {}
        for unit in lay["shops"]:
            s, c, w = typed.get(unit), calc.get(unit), weights[(name, unit)]
            hist, abp, done, _ = history(name, SHOPS[(name, unit)][0])
            to_date = next((t for m, _, t in reversed(w) if t is not None and m in months[cur]), None)
            plan = [s["heat_weight"], c["heats_day"], c["production"],
                    ". ".join(x for x in (c["text"], s["remarks"]) if x)] if c else [None] * 3 + [""]
            rows.append(_row([name, unit, cap[unit], *hist, *_best((_mon(m), v) for m, v, _ in w),
                              abp, done, to_date, *plan]))
        hist, abp, done, full = history(name, ["Total Crude Steel"])
        total = [name, "Total", cap["Total Crude Steel"], *hist, None, "", abp, done, None,
                 None, None, got[1]["cs"] if got else None, ""]
        totals.append((total, full))
        if len(lay["shops"]) > 1:
            rows.append(_row(total, True))
    full = {y: _all_sum(f[y] for _, f in totals) for y in years if y < cur}
    rows.append(_row(["SAIL", "5 plants", _all_sum(t[2] for t, _ in totals), *[full[y] for y in range(cur - N_PAST, cur)],
                      *_best((_short(y), v) for y, v in full.items()), None, "", _sum(t[14] for t, _ in totals),
                      _sum(t[15] for t, _ in totals), None, None, None, _all_sum(t[19] for t, _ in totals), ""], True))
    head = [
        [_h("Plant", 2), _h("Shop", 2), _h("Capacity", 2), *[_h(_short(y)) for y in range(cur - N_PAST, cur)],
         _h(f"Best year since {_short(years[0])}", 1, 2), _h("Best month's heat wt", 1, 2), _h(_short(cur), 1, 3),
         _h(f"{_short(fy)} plan", 1, 4)],
        [*[_h("Act") for _ in range(N_PAST)], _h("Act"), _h("Period"), _h("T"), _h("Month"), _h("ABP"),
         _h("Actual to date"), _h("Heat wt, act (T)"), _h("Heat wt (T)"), _h("Heats/day"), _h("Total"), _h("Remarks")],
    ]
    dec = [0] * (3 + N_PAST) + [0, 0, 1, 0, 0, 0, 1, 1, 1, 0, 0]
    return {"title": f"Steel Melting Shops of SAIL: ABP {fy_label(fy)}", "file": f"ABP_SMS_Plan_{fy_label(fy)}",
            "landscape": True, "notes": [*_versions_note(fy, sel), *lacking],
            "tables": [_table("", head, dec, rows, 17)]}


# ── semis and coke balance ───────────────────────────────────────────────────

def balance_report(fy):
    sel = ap.selected(fy)
    types = ("billet", "bloom", "slab")
    semis, coke = [], []
    for name in ap.LAYOUT:
        if name not in sel:
            semis.append(_row([name] + [None] * 11))
            coke.append(_row([name] + [None] * 11))
            continue
        row, r = sel[name]
        by = {s["type"]: s for s in r["semis"]}
        cells = [by[t][k] if t in by else None for t in types for k in ("needed", "planned", "surplus")]
        semis.append(_row([name, *cells, r["ingot"] or None, r["surplus"]]))
        c, i = r["coke"], row["inputs"]["coke"]
        coke.append(_row([name, r["sinter"]["skip"], r["sinter"]["gross"], r["hm"], r["hm_tpd"], c["bf_coke_tpd"],
                          i["screening_loss"], c["skip_tpd"], i["coke_rate"], c["needed_tpd"], c["surplus_tpd"],
                          c["surplus"]]))
    complete = all(p in sel for p in ap.LAYOUT)

    def total(rows, skip=()):
        return _row(["5 plants"] + [None if not complete or k in skip else _sum(r["cells"][k] for r in rows)
                                    for k in range(1, 12)], True)
    semis.append(total(semis))
    coke.append(total(coke, skip=(6, 8)))
    three = [_h("Needed"), _h("Planned"), _h("Surplus")]
    return {"title": f"Semis and Coke Balance: ABP {fy_label(fy)}", "file": f"ABP_Semis_Coke_Balance_{fy_label(fy)}",
            "landscape": True, "notes": [*_versions_note(fy, sel), "A negative surplus is a shortage to be met by IPT."],
            "tables": [
                _table("Semis ('000 T)", [[_h("Plant", 2), _h("Billets", 1, 3), _h("Blooms", 1, 3), _h("Slabs", 1, 3),
                                           _h("Ingot", 2), _h("Total surplus", 2)], three * 3], [0] * 12, semis),
                _table("Sinter and coke", [[_h(x) for x in (
                    "Plant", "Skip sinter ('000 T)", "Gross sinter ('000 T)", "Hot Metal ('000 T)", "Hot Metal (tpd)",
                    "BF coke (tpd)", "Screening loss (%)", "Skip coke (tpd)", "Coke rate (kg/THM)", "Coke needed (tpd)",
                    "Coke surplus (tpd)", "Coke surplus ('000 T)")]], [0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0], coke)]}


REPORTS = {"bf": bf_report, "sms": sms_report, "balance": balance_report}


# ── one version, and two compared ────────────────────────────────────────────

@lru_cache(maxsize=16)
def _limits(plant, fy, _version):
    month = fy_months(fy)[-1]
    caps = {label: get_installed_capacity(plant, items[0], month) for label, items in MILLS[plant][1] if items}
    data, plants = _bf_data(fy - 1)
    p, recent = plants[plant], _last3(data)
    every = [m for y in range(fy - 10, fy) for m in fy_months(y)]
    return {
        "mill_capacity": caps,
        "productivity": {u: max((ln.rate(("bf_productivity",), m) or 0 for m in recent), default=0)
                         for u, ln in p.lines.items()},
        "heat_weight": {shop: max((v or 0 for _, v, _ in rows), default=0)
                        for (pl, shop), rows in _heat_weights(every).items() if pl == plant},
    }


def limits(plant, fy):
    """The DB figures the checks compare against (cached until the data changes)."""
    if plant in ap.SMALL:
        return {}
    v = data_version.current()
    return _limits.__wrapped__(plant, fy, v) if v is None else _limits(plant, fy, v)


def calculate(plant, fy, inputs):
    """(clean inputs, result, checks); ValueError on a bad input."""
    clean = ap.validate(plant, fy, inputs)
    res = ap.compute(plant, fy, clean, ap.working_volumes()[plant])
    return clean, res, ap.checks(plant, clean, res, limits(plant, fy))


def _summary(r):
    rows = [("Hot Metal", r["hm"]), ("Crude Steel", r["cs"])]
    if "cs_hm_pct" in r:
        rows += [("Crude Steel, % of Hot Metal", r["cs_hm_pct"]), ("Finished Steel", r["finished"]),
                 ("Semis surplus", r["surplus"])]
    return rows + [("Saleable Steel", r["saleable"])]


def version_report(row, inputs, r, warnings):
    plant, wv = row["plant"], ap.working_volumes()[row["plant"]]

    def simple(title, heads, dec, rows):
        return _table(title, [[_h(x) for x in heads]], dec, [_row(list(c)) for c in rows])
    tables = [simple("Summary ('000 T)", ["Item", "Plan"], [0, 1], _summary(r))]
    if plant in ap.LAYOUT:
        tables += [
            simple("Blast furnaces", ["BF", "W.V. (m³)", "CR days", "S/d days", "Avail. days", "T/m³/day", "Prod", "tpd",
                                      "Remarks"], [0, 0, 0, 0, 0, 3, 0, 0, 0],
                   [(f["unit"], wv.get(f["unit"]), f["cr_days"], f["sd_days"], c["available"], f["productivity"], c["production"],
                     c["tpd"], f["remarks"]) for f, c in zip(inputs["furnaces"], r["furnaces"])]),
            simple("Steel melting shops", ["Shop", "Heat wt (T)", "Heats/day", "Total", "Converter days", "Remarks"],
                   [0, 1, 1, 0, 0, 0], [(s["unit"], s["heat_weight"], c["heats_day"], c["production"], c["text"],
                                         s["remarks"]) for s, c in zip(inputs["shops"], r["shops"])]),
            simple("Mills", ["Mill", "Plan", "Yield (%)", "Rolls", "Needed"], [0, 0, 2, 0, 0],
                   [(m["key"], m["plan"], m["yield"], c["feed"] or "", c["feed_needed"])
                    for m, c in zip(inputs["mills"], r["mills"])]),
            simple("Semis", ["Type", "Needed", "Planned", "Surplus"], [0, 0, 0, 0],
                   [(s["type"].capitalize(), s["needed"], s["planned"], s["surplus"]) for s in r["semis"]]
                   + ([("Ingot", None, r["ingot"], r["ingot"])] if r["ingot"] else [])
                   + [("Total", sum(s["needed"] for s in r["semis"]), r["cs"], r["surplus"])]),
            simple("Sinter and coke", ["Item", "Value"], [0, 0], [
                ("Gross sinter required ('000 T)", r["sinter"]["gross"]), ("Skip coke available (tpd)", r["coke"]["skip_tpd"]),
                ("Coke required (tpd)", r["coke"]["needed_tpd"]), ("Coke surplus ('000 T)", r["coke"]["surplus"])]),
        ]
    return {"title": f"{plant}: ABP {row['fy']}, {row['name']}", "file": f"ABP_{plant}_{row['fy']}_{row['id']}",
            "landscape": False, "notes": [x for x in (row["note"], *(f"Check: {w}" for w in warnings)) if x],
            "tables": tables}


def compare_report(a, b):
    """Two versions (row, inputs, result) of one plant, with the difference."""
    def lines(inputs, r):
        out = _summary(r)
        if "furnaces" in r:
            out += [(f"{f['unit']} Hot Metal", f["production"]) for f in r["furnaces"]]
            out += [(f"{s['unit']} Crude Steel", s["production"]) for s in r["shops"]]
            out += [(f"{m['key']} plan", m["plan"]) for m in r["mills"]]
            out += [("Gross sinter required", r["sinter"]["gross"]), ("Coke surplus", r["coke"]["surplus"])]
        return out
    rows = [[label, x, y, None if x is None or y is None else y - x]
            for (label, x), (_, y) in zip(lines(*a[1:]), lines(*b[1:]))]
    names = [f"{v[0]['fy']} {v[0]['name']}" for v in (a, b)]
    return {"title": f"{a[0]['plant']}: versions compared", "file": "ABP_compare", "landscape": False, "notes": [],
            "tables": [_table("", [[_h(x) for x in ("'000 T", *names, "Difference")]], [0, 1, 1, 1],
                              [_row(c) for c in rows])]}


# ── PDF and Excel ────────────────────────────────────────────────────────────

def _fmt(v, dec):
    if v is None:
        return ""
    if isinstance(v, str):
        return v
    s = f"{v:.{dec}f}"
    return s[1:] if s.startswith("-") and not s.strip("-0.") else s


def build_html(rep, colors):
    blk, plan = colors.get("border_black", "#000000"), colors.get("abp_plan_bg", "#DCE6F1")
    body = []
    for t in rep["tables"]:
        head = "".join("<tr>" + "".join(f'<th rowspan="{h["rs"]}" colspan="{h["cs"]}">{escape(h["t"])}</th>' for h in r)
                       + "</tr>" for r in t["head"])
        rows = []
        for r in t["rows"]:
            cells = []
            for k, v in enumerate(r["cells"]):
                cls = ("txt " if isinstance(v, str) and (k < 2 or len(v) > 12) else "") + \
                      ("long " if isinstance(v, str) and len(v) > 12 else "") + \
                      ("plan" if t["plan_from"] is not None and k >= t["plan_from"] else "")
                cells.append(f'<td class="{cls}">{escape(_fmt(v, t["dec"][k]))}</td>')
            rows.append(f'<tr class="{"tot" if r["total"] else ""}">{"".join(cells)}</tr>')
        title = f'<h3>{escape(t["title"])}</h3>' if t["title"] else ""
        body.append(f'{title}<table><thead>{head}</thead><tbody>{"".join(rows)}</tbody></table>')
    notes = "".join(f'<p>{escape(n)}</p>' for n in rep["notes"])
    css = f"""
  body {{ font-family: Arial, sans-serif; margin: 0; color: {colors.get("text_black", "#000000")};
         -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
  h2 {{ font-family: 'Times New Roman', serif; font-size: 13pt; margin: 0 0 2px; text-align: center; }}
  h3 {{ font-size: 9pt; margin: 7px 0 2px; }}
  p {{ font-size: 7.5pt; margin: 3px 0 0; }}
  .unit {{ font-size: 7pt; text-align: right; }}
  table {{ border-collapse: collapse; width: 100%; }}
  th, td {{ border: 1px solid {blk}; padding: 1px 3px; text-align: center; white-space: nowrap; font-size: 8pt; }}
  th {{ white-space: normal; }}
  td.txt {{ text-align: left; }}
  td.long {{ white-space: normal; min-width: 150px; }}
  tr.tot td {{ font-weight: 700; }}
  .plan {{ background: {plan}; }}
"""
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>{css}</style></head><body><section class="sheet">'
            f'<h2>{escape(rep["title"])}</h2><div class="unit">Unit: \'000 T unless stated</div>{"".join(body)}{notes}'
            '</section></body></html>')


_FIT_JS = """([W, H]) => {
    const sheet = document.querySelector('.sheet');
    const w = Math.max(...Array.from(sheet.querySelectorAll('table'), t => t.scrollWidth));
    const scale = Math.min(1, W / w, H / sheet.getBoundingClientRect().height);
    if (scale < 1) { sheet.style.width = (W / scale) + 'px'; sheet.style.zoom = scale; }
}"""


def render_pdf(rep, colors):
    """One A4 page. Synchronous; call from a plain-def FastAPI handler (threadpool)."""
    from playwright.sync_api import sync_playwright
    w, h = (1062, 730) if rep["landscape"] else (733, 1058)     # A4 minus 8 mm margins at 96 dpi
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": w, "height": h})
        page.emulate_media(media="print")
        page.set_content(build_html(rep, colors), wait_until="load")
        page.evaluate(_FIT_JS, [w, h])
        pdf = page.pdf(format="A4", landscape=rep["landscape"], print_background=True,
                       margin={k: "8mm" for k in ("top", "right", "bottom", "left")})
        browser.close()
    return pdf


def build_xlsx(rep, colors):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    plan = PatternFill("solid", fgColor=colors.get("abp_plan_bg", "#DCE6F1").lstrip("#").upper())
    thin = Side(style="thin")
    box = Border(left=thin, right=thin, top=thin, bottom=thin)
    wb = Workbook()
    ws = wb.active
    ws.title = "ABP"
    ws.cell(1, 1, rep["title"]).font = Font(bold=True, size=13)
    ws.cell(2, 1, "Unit: '000 T unless stated").font = Font(size=8)
    r, widths = 3, {}
    for t in rep["tables"]:
        if t["title"]:
            ws.cell(r, 1, t["title"]).font = Font(bold=True)
            r += 1
        taken = set()
        for head in t["head"]:
            c = 1
            for h in head:
                while (r, c) in taken:
                    c += 1
                if h["rs"] * h["cs"] > 1:
                    ws.merge_cells(start_row=r, start_column=c, end_row=r + h["rs"] - 1, end_column=c + h["cs"] - 1)
                ws.cell(r, c, h["t"])
                for rr in range(r, r + h["rs"]):
                    for cc in range(c, c + h["cs"]):
                        taken.add((rr, cc))
                        cell = ws.cell(rr, cc)
                        cell.border, cell.font = box, Font(bold=True, size=9)
                        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            r += 1
        for row in t["rows"]:
            for k, v in enumerate(row["cells"]):
                # a typed remark starting with '=' must stay text, not become a formula
                cell = ws.cell(r, k + 1)
                cell.value = v
                if isinstance(v, str):
                    cell.data_type = "s"
                    widths[k] = max(widths.get(k, 0), min(len(v) + 2, 60))
                else:
                    cell.number_format = "0" if not t["dec"][k] else "0." + "0" * t["dec"][k]
                cell.border, cell.font = box, Font(bold=row["total"], size=9)
                long = isinstance(v, str) and len(v) > 12
                cell.alignment = Alignment(horizontal="left" if long or k == 0 else "center", vertical="center", wrap_text=long)
                if t["plan_from"] is not None and k >= t["plan_from"]:
                    cell.fill = plan
            r += 1
        r += 1
    for n in rep["notes"]:
        cell = ws.cell(r, 1)
        cell.value, cell.data_type, cell.font = n, "s", Font(size=8)
        r += 1
    for k in range(max(len(t["dec"]) for t in rep["tables"])):
        ws.column_dimensions[get_column_letter(k + 1)].width = max(9, widths.get(k, 0))
    ws.page_setup.orientation = "landscape" if rep["landscape"] else "portrait"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
