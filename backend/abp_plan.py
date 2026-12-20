"""ABP plan of one plant for one FY (/reports/abp, tab 'abp-plan'), after the
workbook "ABP 27-28 R-1.xlsx": the typed inputs of a version (table
abp_plan_version, one JSON object) and everything calculated from them.

Quantities '000 T, D = calendar days of the FY; W.V. (working volume) and the
capacities are not plan inputs but fixed plant data, read by facilities():
  furnace  available = D - CR - shutdown; production = W.V. x productivity x available
  shop     heats = sum(days x heats/day), the days no line covers at rest_rate
  mill     cast steel needed = plan / rolling yield / caster yield
  semis    planned per type, one type taking the rest of Crude Steel; surplus = planned - needed
  saleable Finished Steel + semis surplus (not below 0)
A fixed layout per plant (furnaces, shops, mills, semis types) is in LAYOUT;
STARTING holds the workbook's figures. ASP, SSP and VISL are typed totals."""

import copy
import json
import math

from app_actual_trend import fy_label, fy_months
from repo import conn as rc
from repo import misc as rmisc
from repo.capacity import get_installed_capacity

# mills: (label as on the Mills tab, semis type it rolls | 'coil' | None, counts in Finished Steel)
# balance: the semis type that takes the rest of Crude Steel.
# coil_mill: makes the coil the 'coil' mills roll; coil_to_finished: what they leave is Finished Steel.
LAYOUT = {
    "BSP": {"furnaces": ["BF-4", "BF-5", "BF-6", "BF-7", "BF-8"], "shops": ["SMS-2", "SMS-3"],
            "mills": [("WRM", "billet", True), ("MM", "billet", True), ("PM", "slab", True),
                      ("BRM", "billet", True), ("RSM", "bloom", True), ("URM", "bloom", True)],
            "semis": ["billet", "bloom", "slab"], "balance": "slab"},
    "DSP": {"furnaces": ["BF-2", "BF-3", "BF-4"], "shops": ["SMS"],
            "mills": [("MM", "billet", True), ("SM(150)", "bloom", True), ("MSM", "bloom", True), ("WAP", "bloom", True)],
            "semis": ["billet", "bloom"], "balance": "billet"},
    "RSP": {"furnaces": ["BF-1", "BF-4", "BF-5"], "shops": ["SMS-1", "SMS-2"],
            "mills": [("HSM-2 total HR Coils", "slab", False), ("HSM-2(Coils/Plts/shts)", None, True),
                      ("NPM", "slab", True), ("PM", "slab", True), ("ERW", "coil", True), ("SW", "coil", True),
                      ("CRNO", "coil", True)],
            "semis": ["slab"], "balance": "slab", "coil_mill": "HSM-2 total HR Coils", "coil_to_finished": False},
    "BSL": {"furnaces": ["BF-1", "BF-2", "BF-3", "BF-4", "BF-5"], "shops": ["SMS-1", "SMS-2"],
            "mills": [("HSM", "slab", False), ("CRM-1&2", "coil", True), ("CRM-3", "coil", True)],
            "semis": ["slab"], "balance": "slab", "coil_mill": "HSM", "coil_to_finished": True},
    "ISP": {"furnaces": ["BF-5"], "shops": ["SMS"],
            "mills": [("WRM", "billet", True), ("Bar Mill", "billet", True), ("USM", "bloom", True)],
            "semis": ["billet", "bloom"], "balance": "billet"},
}
SMALL = ("ASP", "SSP", "VISL")        # typed totals only
PLANTS = [*LAYOUT, *SMALL]
RSP_SALE = "HSM-2(Coils/Plts/shts)"
OLD_NOTE = "Repair days, yields and remarks are from the workbook's 26-27 sheet: revise for this FY."


WV_PAGE, CAPACITY_PAGE = "Data Entry > Large BF Benchmarking", "Data Entry > Annual Capacity"


def capacity_items(plant):
    """{furnace or shop: its item_capacity item}. An only furnace or shop is the plant."""
    lay = LAYOUT[plant]
    return {**{u: u.replace("-", "#") if len(lay["furnaces"]) > 1 else "Hot Metal" for u in lay["furnaces"]},
            **{u: u if len(lay["shops"]) > 1 else "Total Crude Steel" for u in lay["shops"]}}


def working_volumes():
    """{plant: {furnace: m3}} of the furnaces that have one stored."""
    out = {p: {} for p in PLANTS}
    with rc.cursor() as cur:
        for plant, unit, wv in rmisc.bf_sail_working_volume_rows(cur):
            if wv and plant in out:
                out[plant][unit] = wv
    return out


def facilities(plant, fy):
    """{"wv": {furnace: m3}, "capacity": {furnace, shop, "Hot Metal", "Total
    Crude Steel": installed '000 T/yr or None}} at the FY's last month."""
    if plant in SMALL:
        return {"wv": {}, "capacity": {}}
    items = {**capacity_items(plant), **{i: i for i in ("Hot Metal", "Total Crude Steel")}}
    month = fy_months(fy)[-1]
    return {"wv": working_volumes()[plant],
            "capacity": {k: get_installed_capacity(plant, i, month) for k, i in items.items()}}


def fy_days(fy):
    return 366 if (fy + 1) % 4 == 0 and ((fy + 1) % 100 or (fy + 1) % 400 == 0) else 365


# ── starting values (the workbook) ───────────────────────────────────────────

_ALL = "all"      # CR days of a furnace that is down the whole FY


def _bf(unit, cr, sd, productivity, remarks=""):
    return {"unit": unit, "cr_days": cr, "sd_days": sd, "productivity": productivity, "remarks": remarks}


def _shop(unit, heat_weight, rest_rate, lines=(), rest_conv="", nil_days=0, remarks=""):
    return {"unit": unit, "heat_weight": heat_weight, "nil_days": nil_days,
            "lines": [{"conv": c, "days": d, "rate": r} for c, d, r in lines],
            "rest_conv": rest_conv, "rest_rate": rest_rate, "remarks": remarks}


def _mills(*rows):
    return [{"key": k, "plan": p, "yield": y} for k, p, y in rows]


def _coke(loss, rate, *batteries):
    return {"batteries": [dict(zip(("name", "charge", "pushings", "yield"), b)) for b in batteries],
            "screening_loss": loss, "coke_rate": rate}


def _rsp(furnaces, shops, coke):
    return {
        "furnaces": furnaces, "shops": shops,
        "mills": _mills(("HSM-2 total HR Coils", 3000, 97.5), (RSP_SALE, 2741, None), ("NPM", 1100, 91),
                        ("PM", 575, 94), ("ERW", 75, 90), ("SW", 55, 90), ("CRNO", 75, 88)),
        "semis": {"slab": {"yield": 98.3, "planned": None}}, "ingot": 0, "hm_to_asp": 0,
        "sinter": {"burden": 1700, "pct": 66, "return_pct": 20.4},
        "coke": coke,
    }


STARTING = {
    "BSP": [("Workbook R-1", "", {
        "furnaces": [_bf("BF-4", 4, 11, 1.94), _bf("BF-5", _ALL, 0, 0, "Under repair w.e.f. 6.1.25"),
                     _bf("BF-6", 3, 11, 1.94), _bf("BF-7", 6, 11, 2.18),
                     _bf("BF-8", 13, 10, 2.55, "CR planned twice for axial cyclone jobs")],
        "shops": [_shop("SMS-2", 120, 61.4, [("2 conv.", 77, 52)], "3 conv.",
                        remarks="55 days relining for conv. A; M/c-3 CR for 35 days"),
                  _shop("SMS-3", 168, 64.9, [("2 conv.", 39, 52)], "3 conv.",
                        remarks="Single relining/conv./year: 17 days conv. 1, 11 days conv. 2 and 3")],
        "mills": _mills(("WRM", 550, 95), ("MM", 750, 98), ("PM", 1400, 91.5), ("BRM", 1100, 96.8),
                        ("RSM", 610, 91), ("URM", 1200, 92.5)),
        "semis": {"billet": {"yield": 98.5, "planned": 2590}, "bloom": {"yield": 98, "planned": 2045},
                  "slab": {"yield": 97, "planned": None}},
        "ingot": 0, "hm_to_asp": 0,
        "sinter": {"burden": 1676, "pct": 64.2, "return_pct": 22.82},
        "coke": _coke(9.5, 412, ("All batteries", 16.501, 750, 67.5)),
    })],
    "DSP": [("Workbook R-1", OLD_NOTE, {
        "furnaces": [_bf("BF-2", 45, 8, 2, "Cat-II repair (45 days)"),
                     _bf("BF-3", 14, 8, 1.8, "Shot creting planned twice (7 days each)"),
                     _bf("BF-4", 7, 8, 1.923)],
        "shops": [_shop("SMS", 120.5, 53.7,
                        remarks="Conv. 1 relining 7 days in Jul; conv. 2 relining, stack and hood change 18 days in Apr; "
                                "conv. 3 relining 7 days in May")],
        "mills": _mills(("MM", 450, 95.9), ("SM(150)", 0, 90), ("MSM", 1000, 93), ("WAP", 32, 54.8)),
        "semis": {"billet": {"yield": 100, "planned": None}, "bloom": {"yield": 100, "planned": 1363}},
        "ingot": 9, "hm_to_asp": 36,
        "sinter": {"burden": 1670, "pct": 70, "return_pct": 18.4},
        "coke": _coke(11, 441, ("All batteries", 16.8, 325, 69)),
    })],
    "RSP": [
        ("2 BF", OLD_NOTE, _rsp(
            [_bf("BF-1", 7, 8, 2.36, "CR for shot creting for 4 days (3 days revival)"),
             _bf("BF-4", _ALL, 0, 0, "Not in operation"),
             _bf("BF-5", 7, 8, 2.88, "CR for shot creting for 4 days (3 days revival)")],
            [_shop("SMS-1", 68, 9, rest_conv="1 conv.", nil_days=27,
                   remarks="Conv. P: 15 + 12 days for 2 relinings and movable hood change"),
             _shop("SMS-2", 158, 78, [("2 conv.", 45, 54)], "3 conv.",
                   remarks="Conv. A, B, C: 15 days each for relining and allied jobs")],
            _coke(14, 373, ("COB 1-5", 15.9, 345.9, 68.5), ("COB-6", 30.26, 90, 66.8)))),
        ("3 BF", OLD_NOTE, _rsp(
            [_bf("BF-1", 7, 8, 2, "CR for shot creting for 4 days (3 days revival)"),
             _bf("BF-4", 91, 6, 1.6, "Workbook assumes operation from July"),
             _bf("BF-5", 7, 8, 2.87, "CR for shot creting for 4 days (3 days revival)")],
            [_shop("SMS-1", 68, 20.4, [("1 conv.", 36, 17)], "2 conv.",
                   remarks="Conv. P, Q: 9 days each for relining and movable hood change; conv. Q: 18 days 2nd relining "
                           "and shell change"),
             _shop("SMS-2", 158, 79.5, [("2 conv.", 36, 54)], "3 conv.",
                   remarks="Conv. A, B, C: relining and allied jobs")],
            _coke(14, 400, ("COB 1-5 and 6, equivalent", 15.9, 519.6, 68.6)))),
    ],
    "BSL": [("Workbook R-1", OLD_NOTE, {
        "furnaces": [_bf("BF-1", 5, 8, 2.1, "Shot creting for 5 days"),
                     _bf("BF-2", 11, 7, 2.1, "Stove 2.3 connection 6 days; stove 2.2 disconnection and "
                                                         "shot creting 5 days"),
                     _bf("BF-3", 15, 8, 2.15, "Blow in"), _bf("BF-4", 5, 8, 2.05),
                     _bf("BF-5", _ALL, 0, 0, "Blow down")],
        "shops": [_shop("SMS-1", 120, 30, [("1 conv.", 45, 22)], "2 conv.",
                        remarks="Conv. D CR twice (15 days each); conv. E CR (15 days)"),
                  _shop("SMS-2", 285, 40, [("1 conv.", 45, 27.3)], "2 conv.",
                        remarks="Conv. 2: 12 days relining with hood/skirt change; conv. 1: 33 days relining with "
                                "throat change and secondary emission control project")],
        "mills": _mills(("HSM", 4600, 97), ("CRM-1&2", 660, 90), ("CRM-3", 1000, 93)),
        "semis": {"slab": {"yield": 100, "planned": None}}, "ingot": 0, "hm_to_asp": 0,
        "sinter": {"burden": 1700, "pct": 60, "return_pct": 18},
        "coke": _coke(12, 420, ("All batteries", 20.5, 525, 70)),
    })],
    "ISP": [("Workbook R-1", OLD_NOTE + " Heats/day is the workbook's 52.5 for the whole year; its converter-day "
                             "table gave only 80% of Hot Metal and was not used.", {
        "furnaces": [_bf("BF-5", 14, 10, 2.642, "4th stove connection (10+4 days) during Apr-May")],
        "shops": [_shop("SMS", 157, 52.5)],
        "mills": _mills(("WRM", 550, 96), ("Bar Mill", 950, 96.5), ("USM", 850, 94.75)),
        "semis": {"billet": {"yield": 100, "planned": None}, "bloom": {"yield": 100, "planned": 900}},
        "ingot": 0, "hm_to_asp": 0,
        "sinter": {"burden": 1637, "pct": 68.2, "return_pct": 18},
        "coke": _coke(10, 385, ("All batteries", 17.2, 274, 71.5)),
    })],
    "ASP": [("Workbook R-1", OLD_NOTE, {"hm": 0, "cs": 138.17, "saleable": 140.53})],
    "SSP": [("Workbook R-1", OLD_NOTE, {"hm": 0, "cs": 180, "saleable": 320})],
    "VISL": [("Workbook R-1", OLD_NOTE, {"hm": 0, "cs": 0, "saleable": 42.7})],
}


def fit_to_fy(inputs, fy):
    """A copy whose days fit the FY: a furnace down all year stays so in a
    365- or 366-day year, and no furnace's days exceed it."""
    out = copy.deepcopy(inputs)
    days = fy_days(fy)
    for f in out.get("furnaces", []):
        if f["cr_days"] == _ALL or f["cr_days"] + f["sd_days"] >= 365:
            f["cr_days"], f["sd_days"] = days, 0
    for s in out.get("shops", []):       # a 366-day shop with no remaining days, copied to 365
        over = s["nil_days"] + sum(x["days"] for x in s["lines"]) - days
        for x in [*s["lines"], s]:
            k = "nil_days" if x is s else "days"
            cut = max(0, min(over, x[k]))
            x[k] -= cut
            over -= cut
    return out


def starting_versions(plant, fy):
    """[(name, note, inputs)]: the workbook's figures, the first to be selected."""
    return [(name, note, fit_to_fy(inputs, fy)) for name, note, inputs in STARTING[plant]]


# ── validation ───────────────────────────────────────────────────────────────

def _num(obj, key, where, *, lo=0.0, hi=1e6, above=False):
    v = obj.get(key) if isinstance(obj, dict) else None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError(f"{where}: enter a number")
    if v < lo or v > hi or (above and v == lo):
        raise ValueError(f"{where}: must be {'above' if above else 'at least'} {lo:g} and at most {hi:g}")
    return v


def _text(obj, key, limit=500):
    v = obj.get(key) or ""
    if not isinstance(v, str) or len(v) > limit:
        raise ValueError(f"{key}: text of at most {limit} characters")
    return v.strip()


def _by_key(rows, key, names, what):
    """The rows in the layout's order; each name exactly once."""
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows) \
            or sorted(str(r.get(key)) for r in rows) != sorted(names):
        raise ValueError(f"{what}: expected {', '.join(names)}")
    return [next(r for r in rows if r[key] == n) for n in names]


def validate(plant, fy, inputs):
    """The inputs with only the known fields, or ValueError naming the first bad one."""
    if plant not in PLANTS:
        raise ValueError(f"Unknown plant {plant}")
    if not isinstance(inputs, dict):
        raise ValueError("inputs must be an object")
    if plant in SMALL:
        return {k: _num(inputs, k, f"{plant} {label}")
                for k, label in (("hm", "Hot Metal"), ("cs", "Crude Steel"), ("saleable", "Saleable Steel"))}
    lay, days = LAYOUT[plant], fy_days(fy)

    furnaces = []
    for f in _by_key(inputs.get("furnaces"), "unit", lay["furnaces"], "Blast furnaces"):
        u = f["unit"]
        row = {"unit": u, "cr_days": _num(f, "cr_days", f"{u} CR days", hi=days),
               "sd_days": _num(f, "sd_days", f"{u} shutdown days", hi=days),
               "productivity": _num(f, "productivity", f"{u} productivity", hi=10), "remarks": _text(f, "remarks")}
        if row["cr_days"] + row["sd_days"] > days:
            raise ValueError(f"{u}: CR and shutdown days exceed the year's {days} days")
        furnaces.append(row)

    shops = []
    for s in _by_key(inputs.get("shops"), "unit", lay["shops"], "Steel shops"):
        u, raw = s["unit"], s.get("lines")
        if not isinstance(raw, list) or len(raw) > 10 or not all(isinstance(x, dict) for x in raw):
            raise ValueError(f"{u}: at most 10 converter lines")
        lines = [{"conv": _text(x, "conv", 40), "days": _num(x, "days", f"{u} converter days", hi=days),
                  "rate": _num(x, "rate", f"{u} heats/day", hi=500)} for x in raw]
        row = {"unit": u,
               "heat_weight": _num(s, "heat_weight", f"{u} heat weight", hi=1000, above=True),
               "nil_days": _num(s, "nil_days", f"{u} nil-production days", hi=days), "lines": lines,
               "rest_conv": _text(s, "rest_conv", 40), "rest_rate": _num(s, "rest_rate", f"{u} heats/day", hi=500),
               "remarks": _text(s, "remarks")}
        if row["nil_days"] + sum(x["days"] for x in lines) > days:
            raise ValueError(f"{u}: converter days exceed the year's {days} days")
        shops.append(row)

    def pct(obj, key, where):
        return _num(obj, key, where, hi=100, above=True)

    feeds = {k: feed for k, feed, _ in lay["mills"]}
    mills = [{"key": m["key"], "plan": _num(m, "plan", f"{m['key']} plan"),
              "yield": pct(m, "yield", f"{m['key']} yield") if feeds[m["key"]] else None}
             for m in _by_key(inputs.get("mills"), "key", [k for k, _, _ in lay["mills"]], "Mills")]

    given = inputs.get("semis")
    if not isinstance(given, dict):
        raise ValueError("Semis: missing")
    semis = {t: {"yield": pct(given.get(t), "yield", f"{t.capitalize()} caster yield"),
                 "planned": None if t == lay["balance"] else _num(given.get(t), "planned", f"{t.capitalize()} planned")}
             for t in lay["semis"]}

    sinter, coke = inputs.get("sinter"), inputs.get("coke")
    batteries = coke.get("batteries") if isinstance(coke, dict) else None
    if not isinstance(batteries, list) or not 1 <= len(batteries) <= 10 or not all(isinstance(b, dict) for b in batteries):
        raise ValueError("Coke ovens: 1 to 10 batteries")
    return {
        "furnaces": furnaces, "shops": shops, "mills": mills, "semis": semis,
        "ingot": _num(inputs, "ingot", "Ingot"), "hm_to_asp": _num(inputs, "hm_to_asp", "Hot Metal to ASP"),
        "sinter": {"burden": _num(sinter, "burden", "Fe burden", hi=5000),
                   "pct": _num(sinter, "pct", "Sinter in burden", hi=100),
                   "return_pct": _num(sinter, "return_pct", "Return sinter", hi=99)},
        "coke": {"batteries": [{"name": _text(b, "name", 40), "charge": _num(b, "charge", "Dry coal charge", hi=1000),
                                "pushings": _num(b, "pushings", "Oven pushings", hi=10000),
                                "yield": pct(b, "yield", "BF coke yield")} for b in batteries],
                 "screening_loss": _num(coke, "screening_loss", "Screening loss", hi=99),
                 "coke_rate": _num(coke, "coke_rate", "Coke rate", hi=2000)},
    }


# ── calculation ──────────────────────────────────────────────────────────────

def _g(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


def _div(a, b):
    return a / b if b else None


def _shop_text(s, rest_days):
    parts = [f"{x['conv'] or 'Part year'} for {_g(x['days'])} days @ {_g(x['rate'])}" for x in s["lines"] if x["days"]]
    if parts or s["nil_days"] or s["rest_conv"]:
        parts.append(f"{s['rest_conv'] or 'Remaining'} for {_g(rest_days)} days @ {_g(s['rest_rate'])}")
        if s["nil_days"]:
            parts.append(f"no production for {_g(s['nil_days'])} days")
    else:
        parts.append(f"{_g(s['rest_rate'])} all year")
    return "Heats/day: " + "; ".join(parts)


def compute(plant, fy, inputs, wv, days=None):
    """Everything calculated from validated inputs and the plant's working
    volumes {furnace: m3}; ValueError when a furnace planned to run has none.
    `days` overrides the FY's (tests against the workbook, which takes 365)."""
    days = days or fy_days(fy)
    if plant in SMALL:
        return {"days": days, **{k: inputs[k] for k in ("hm", "cs", "saleable")}, "finished": None, "mills": []}
    lay = LAYOUT[plant]

    furnaces, volume_days = [], 0
    for f in inputs["furnaces"]:
        avail = max(0, days - f["cr_days"] - f["sd_days"])
        runs = avail and f["productivity"]
        volume = wv.get(f["unit"]) or 0
        if runs and not volume:
            raise ValueError(f"{plant} {f['unit']} has no working volume: enter it in {WV_PAGE}")
        prod = volume * f["productivity"] * avail / 1000
        furnaces.append({"unit": f["unit"], "available": avail, "production": prod, "tpd": _div(prod * 1000, avail)})
        # a furnace planned at no productivity is not working, whatever its days
        volume_days += volume * avail if runs else 0
    hm = sum(f["production"] for f in furnaces)

    shops = []
    for s in inputs["shops"]:
        rest = days - s["nil_days"] - sum(x["days"] for x in s["lines"])
        heats = sum(x["days"] * x["rate"] for x in s["lines"]) + max(0, rest) * s["rest_rate"]
        shops.append({"unit": s["unit"], "rest_days": rest, "heats_day": heats / days,
                      "production": heats * s["heat_weight"] / 1000, "text": _shop_text(s, rest)})
    cs = sum(s["production"] for s in shops)

    feed_of = {k: (feed, fin) for k, feed, fin in lay["mills"]}
    needed, mills, finished = {t: 0.0 for t in [*lay["semis"], "coil"]}, [], 0.0
    for m in inputs["mills"]:
        feed, counts = feed_of[m["key"]]
        need = m["plan"] / m["yield"] * 100 if feed else None
        if feed:
            needed[feed] += need
        finished += m["plan"] if counts else 0
        mills.append({"key": m["key"], "plan": m["plan"], "feed": feed, "feed_needed": need})
    coil_left = None
    if lay.get("coil_mill"):
        coil_left = next(m["plan"] for m in inputs["mills"] if m["key"] == lay["coil_mill"]) - needed["coil"]
        if lay["coil_to_finished"]:
            finished += coil_left

    typed = sum(v["planned"] or 0 for v in inputs["semis"].values())
    semis = []
    for t in lay["semis"]:
        need = needed[t] / inputs["semis"][t]["yield"] * 100
        planned = cs - inputs["ingot"] - typed if t == lay["balance"] else inputs["semis"][t]["planned"]
        semis.append({"type": t, "needed": need, "planned": planned, "surplus": planned - need})
    surplus = cs - sum(x["needed"] for x in semis)

    si, co = inputs["sinter"], inputs["coke"]
    skip = hm * si["burden"] / 1000 * si["pct"] / 100
    coke_tpd = sum(b["charge"] * b["pushings"] * b["yield"] / 100 for b in co["batteries"])
    skip_tpd = coke_tpd * (1 - co["screening_loss"] / 100)
    hm_tpd = hm * 1000 / days
    coke_need = hm_tpd * co["coke_rate"] / 1000
    return {
        "days": days, "furnaces": furnaces, "hm": hm, "hm_tpd": hm_tpd,
        "productivity": _div(hm * 1000, volume_days), "volume_days": volume_days,
        "shops": shops, "cs": cs, "cs_hm_pct": _div(cs * 100, hm - inputs["hm_to_asp"]),
        "mills": mills, "coil_left": coil_left, "finished": finished,
        "semis": semis, "ingot": inputs["ingot"], "surplus": surplus,
        "semis_for_sale": max(0.0, surplus), "saleable": finished + max(0.0, surplus),
        "sinter": {"skip": skip, "gross": skip / (1 - si["return_pct"] / 100)},
        "coke": {"bf_coke_tpd": coke_tpd, "skip_tpd": skip_tpd, "needed_tpd": coke_need,
                 "surplus_tpd": skip_tpd - coke_need, "surplus": (skip_tpd - coke_need) * days / 1000},
    }


def checks(plant, inputs, res, limits):
    """Warnings, worst first; they never block a save. limits (from the DB, any
    may lack a key): mill_capacity, productivity and heat_weight best months."""
    if plant in SMALL:
        return []
    out = []
    pct = res["cs_hm_pct"]
    if pct is None:
        out.append("No Hot Metal planned.")
    elif not 90 <= pct <= 99:
        out.append(f"Crude Steel is {pct:.1f}% of Hot Metal; 90 to 99% is usual.")
    for s in res["semis"]:
        if s["surplus"] < -0.5:
            out.append(f"{s['type'].capitalize()} short by {-s['surplus']:.0f}: needed from other plants (IPT).")
    if res["coil_left"] is not None:
        if res["coil_left"] < 0:
            out.append(f"Hot strip mill coil is {-res['coil_left']:.0f} short of what the downstream mills need.")
        sale = next((m["plan"] for m in inputs["mills"] if m["key"] == RSP_SALE), None)
        if sale is not None and sale > res["coil_left"] + 0.5:
            out.append(f"HSM-2 saleable {sale:.0f} exceeds the {res['coil_left']:.0f} of coil left after CRNO, ERW and SW.")
    for m in inputs["mills"]:
        cap = (limits.get("mill_capacity") or {}).get(m["key"])
        if cap is not None and m["plan"] > cap + 0.5:
            out.append(f"{m['key']} plan {m['plan']:.0f} is above its installed capacity {cap:.0f}.")
    if res["coke"]["surplus"] < -0.5:
        out.append(f"BF coke short by {-res['coke']['surplus']:.0f} for the year.")
    for f in inputs["furnaces"]:
        best = (limits.get("productivity") or {}).get(f["unit"])
        if best and f["productivity"] > best + 0.005:
            out.append(f"{f['unit']} productivity {f['productivity']:.2f} is above its best month of the last 3 years, {best:.2f}.")
    for s in inputs["shops"]:
        best = (limits.get("heat_weight") or {}).get(s["unit"])
        if best and s["heat_weight"] > best + 0.05:
            out.append(f"{s['unit']} heat weight {s['heat_weight']:.1f} is above its best month on record, {best:.1f}.")
    return out


def selected(fy):
    """{plant: (version row, result)} of the FY's selected versions. A plan
    that needs a missing working volume is left out, not understated."""
    out, wv = {}, working_volumes()
    for row in rmisc.abp_plan_rows(fy_label(fy)):
        if row["is_selected"] and row["plant"] in PLANTS:
            inputs = json.loads(row["inputs"])
            try:
                out[row["plant"]] = ({**row, "inputs": inputs}, compute(row["plant"], fy, inputs, wv[row["plant"]]))
            except ValueError:
                continue
    return out


def plan_results(fy):
    """{plant: result} of the FY's selected versions (the plan columns of the
    Production Projection and Mills tabs)."""
    return {p: res for p, (_, res) in selected(fy).items()}
