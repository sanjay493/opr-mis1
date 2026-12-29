"""RMT "Saleable Steel production plan and availability" report
(/data-entry/production-techno?tab=rmt-avail; api_rmt_avail.py serves it as
JSON, .xlsx and .pdf), laid out as the RMT meeting's Excel sheet.

Per product row: APP and Operating Plan come from production_monthly /
production_op_monthly through main._op_cmp_cells (the OP vs APP vs Actual
report's reader, as rmt_plan.py does), IPT from ipt_monthly (planned semis
tonnes leaving the plant), and Export, PS+IC, Stock and remarks are typed
(repo.misc.rmt_avail_manual). Availability for Home sales and every subtotal
are calculated. Units '000 T."""
import month_utils
from constants import ALL_PLANTS
from rmt_plan import mon_label
from repo import ipt as ripts
from repo import misc as rmisc
from repo import conn as rconn

# the value columns summed into subtotals and groups
SUM_COLS = ("app", "op", "ipt", "export_qty", "ps_ic", "stock", "avail")

# ipt_monthly items that are semis, the only IPT the sheet's IPT column carries
IPT_SEMIS = ("CC Slabs", "CC Blooms", "CC Billets", "CC Billets (105 sq mm)", "Spade/ 2Pi / Jackal Slabs")

# avail: "net" = OP - Export - PS+IC - IPT; "net_stock" adds Stock (the sheet's
# D+I-F-G-H rows); "op" = OP.
_ROWS = []


def _plant(code, label):
    _ROWS.append({"key": f"{code}.hdr", "kind": "plant", "plant": code, "label": label})


def _item(key, plant, label, items=(), avail="net", ipt=False, in_total=True, app_items=None):
    # app_items: the DB items APP sums when it differs from the OP items
    _ROWS.append({"key": key, "kind": "item", "plant": plant, "label": label, "items": tuple(items),
                  "app_items": tuple(items if app_items is None else app_items),
                  "avail": avail, "ipt": ipt, "in_total": in_total})


def _total(plant):
    _ROWS.append({"key": f"{plant}.total", "kind": "subtotal", "plant": plant, "label": "Saleable Steel"})


def _group(key, label, terms):
    _ROWS.append({"key": key, "kind": "group", "plant": None, "label": label, "terms": terms})


_plant("BSP", "BHILAI STEEL PLANT (BSP)")
_item("BSP.wire_rods", "BSP", "Wire Rods", ["WIRERODS"])
_item("BSP.mm", "BSP", "MM", ["MM"])
_item("BSP.brm", "BSP", "Rounds & Bars (BRM)", ["BARS&RODMILL"],
      app_items=["TMT BARS(MM)", "TMT COILS(WRM)", "OTHERS(WRM)", "LT STRS(MM)"])
_item("BSP.rsm", "BSP", "Rail (RSM)", ["RSM_RAIL"])
_item("BSP.urm", "BSP", "Rail (URM)", ["URM_RAIL"])
_item("BSP.hy_strs", "BSP", "Hy.Struls.")
_item("BSP.plates", "BSP", "Plates", ["PLATEMILL"])
_item("BSP.semis", "BSP", "Semis Total", ["Saleable Semis"], ipt=True)
_total("BSP")
_plant("DSP", "DURGAPUR STEEL PLANT (DSP)")
_item("DSP.sm", "DSP", "Med Structurals (SM)", ["SM"], avail="op")
_item("DSP.msm", "DSP", "Med Structurals (MSM)", ["MSM"], avail="op")
_item("DSP.mm", "DSP", "Round & bars (MM)", ["MM"], avail="op")
_item("DSP.wheel", "DSP", "Wheel & Axle", ["WAP"], avail="op")
_item("DSP.spu_k", "DSP", "SPU Kandrori", avail="op")
_item("DSP.spu_j", "DSP", "SPU Jagdishpur", ["SPU Jagdishpur"], avail="op")
_item("DSP.semis", "DSP", "Semis", ["Saleable Semis"], ipt=True)
_total("DSP")
_plant("RSP", "ROURKELA STEEL PLANT (RSP)")
_item("RSP.opm", "RSP", "Old Plate Mill (OPM)", ["OPM Plate"], "net_stock")
_item("RSP.npm", "RSP", "New Plate Mill", ["NPM Plate"], "net_stock")
_item("RSP.hrp", "RSP", "HR Plates", avail="net_stock")
_item("RSP.hrp_new", "RSP", "HR Plates (new)", ["HSM-2 HR Plate"], "net_stock")
_item("RSP.hrp_ssl_old", "RSP", "HRP (exisiting SSL)", avail="net_stock", in_total=False)
_item("RSP.hrp_ssl_new", "RSP", "HRP ( new SSL)", avail="net_stock", in_total=False)
_item("RSP.hrc", "RSP", "HR Coils", avail="net_stock")
_item("RSP.hrc_new", "RSP", "HR Coils(new)", ["HSM-2 HR Coil (Sale)"], "net_stock")
_item("RSP.crno", "RSP", "CRNO", ["CRNO Coils"], "net_stock")
_item("RSP.erw", "RSP", "ERW Pipes", ["ERW Pipes"], "net_stock")
_item("RSP.sw", "RSP", "SW Pipes", ["SW Pipes"], "net_stock")
_item("RSP.semis", "RSP", "Semis", avail="net_stock")
_total("RSP")
_plant("BSL", "BOKARO STEEL PLANT (BSL)")
_item("BSL.hrp", "BSL", "HR Plates", ["HSM HR Plate"], "net_stock")
_item("BSL.hrc", "BSL", "HR Coils", ["HSM HR Coil (Sale)"], "net_stock")
_item("BSL.hrs", "BSL", "HR Sheets", ["HR Sheet"], "net_stock")
_item("BSL.cr_old", "BSL", "CR Coils/Sheets (old)", ["CR(1&2) Total Saleable"], "net_stock")
_item("BSL.cr_new", "BSL", "CR Coils/Sheets (new)", ["CR III Total Saleable"], "net_stock")
_item("BSL.gp_old", "BSL", "GP/GC Sheets (old)", ["GP/GC"], "net_stock")
_item("BSL.gp_new", "BSL", "GP/GC Sheets (New)", ["GPC3"], "net_stock")
_item("BSL.thick", "BSL", "Thick plate", avail="net_stock")
_item("BSL.semis", "BSL", "Semis", ["Saleable Semis"], "net_stock", ipt=True)
_total("BSL")
_plant("ISP", "IISCO STEEL PLANT (ISP)")
_item("ISP.rb", "ISP", "Round & Bars", ["BARMILL"])
_item("ISP.usm", "ISP", "USM", ["USMILL"])
_item("ISP.wrm", "ISP", "WRM", ["WRMILL"])
_item("ISP.semis", "ISP", "Semis", ["Saleable Semis"], ipt=True)
_total("ISP")
_group("G.5isp", "5 ISPs", [("+", f"{p}.total") for p in ("BSP", "DSP", "RSP", "BSL", "ISP")])
_group("G.lp", "LP", [("+", "BSP.total"), ("-", "BSP.plates"), ("+", "DSP.total"), ("+", "ISP.total")])
_group("G.fp", "FP", [("+", "BSP.plates"), ("+", "RSP.total"), ("+", "BSL.total")])
_item("ASP.main", "ASP", "ASP", ["Saleable Steel"], "op")
_item("SSP.carbon", "SSP", "SSP (Carbon Steel)", ["Carbon Steel Production"], "op")
_item("SSP.stainless", "SSP", "SSP (Stainless Steel)", avail="op")
_item("VISL.main", "VISL", "VISP", ["Saleable Steel"], "op")
_group("G.sail", "SAIL (Total)", [("+", k) for k in ("G.5isp", "ASP.main", "SSP.carbon", "SSP.stainless", "VISL.main")])

ROWS = _ROWS


def form_keys() -> set:
    """Every row that can carry typed values / remarks."""
    return {r["key"] for r in ROWS}


def _num(v):
    return None if v is None else float(v)


def _sum(vals, sign=1):
    vals = [v for v in vals if v is not None]
    return sign * sum(vals) if vals else None


def _mapped(cells, plant, items, key):
    vals = [_num(cells.get((plant, i), {}).get(key)) for i in items]
    return _sum(vals)


# the plant-level items the auto remark quotes, as the sheet's "APP (HM:577; CS:564; SS:506)"
_AUTO_ITEMS = (("HM", "Hot Metal"), ("CS", "Total Crude Steel"), ("SS", "Saleable Steel"))
_FIVE = ("BSP", "DSP", "RSP", "BSL", "ISP")


def _auto_line(cells: dict, plants, key: str):
    """'APP (HM:577; CS:564; SS:506)' / 'OP (...)' summed over `plants`; a figure
    with no value is left out, None when none has one. For several plants an OP is
    left out while a plant with an APP has no OP (as rmt_plan's totals)."""
    parts = []
    for tag, item in _AUTO_ITEMS:
        got = [cells.get((p, item), {}) for p in plants]
        if key == "op" and len(plants) > 1 and any(g.get("app") and g.get("op") is None for g in got):
            continue
        v = _sum([_num(g.get(key)) for g in got])
        if v is not None:
            parts.append(f"{tag}:{round(v)}")
    return f"{key.upper()} ({'; '.join(parts)})" if parts else None


def _auto_remark(spec: dict, cells: dict):
    """The default remark of a plant header (APP), plant subtotal (OP), and the
    5 ISPs / SAIL rows (both lines); None for other rows."""
    key, plant = spec["key"], spec["plant"]
    if spec["kind"] == "plant":
        return _auto_line(cells, [plant], "app")
    if spec["kind"] == "subtotal":
        return _auto_line(cells, [plant], "op")
    if key in ("G.5isp", "G.sail"):
        plants = _FIVE if key == "G.5isp" else ALL_PLANTS
        lines = [_auto_line(cells, plants, k) for k in ("app", "op")]
        return "\n".join(x for x in lines if x) or None
    return None


def compute(cells: dict, ipt: dict, manual: dict) -> list:
    """The report rows: cells {(plant, item): {"app", "op"}} ('000 T), ipt
    {plant: '000 T leaving as semis}, manual rmisc.rmt_avail_manual()'s dict.
    Each row: key, kind, label, app, op, ipt, export_qty, ps_ic, stock, avail,
    remarks (typed, else remarks_auto: plant APP / OP text from the database), app_mapped / op_mapped (value came from the database), op_is_app
    (no OP anywhere, so OP = APP as the sheet does)."""
    out = {}
    for spec in ROWS:
        key, kind = spec["key"], spec["kind"]
        typed = manual.get(key) or {}
        auto = _auto_remark(spec, cells)
        row = {"key": key, "kind": kind, "label": spec["label"], "plant": spec["plant"],
               "remarks": (typed.get("remarks") or "").strip() and typed["remarks"] or auto, "remarks_auto": auto,
               "app": None, "op": None, "ipt": None,
               "export_qty": None, "ps_ic": None, "stock": None, "avail": None,
               "app_mapped": False, "op_mapped": False, "op_is_app": False,
               "editable": kind == "item", "has_stock": spec.get("avail") == "net_stock"}
        if kind == "item":
            m_app = _mapped(cells, spec["plant"], spec["app_items"], "app")
            m_op = _mapped(cells, spec["plant"], spec["items"], "op")
            t_app, t_op = _num(typed.get("app_typed")), _num(typed.get("op_typed"))
            app = t_app if t_app is not None else m_app
            op = t_op if t_op is not None else m_op
            row["app_mapped"], row["op_mapped"] = m_app is not None, m_op is not None
            if op is None and app is not None:
                op, row["op_is_app"] = app, True
            row.update(app=app, op=op, export_qty=_num(typed.get("export_qty")), ps_ic=_num(typed.get("ps_ic")),
                       stock=_num(typed.get("stock")) if spec["avail"] == "net_stock" else None)
            if spec["ipt"]:
                row["ipt"] = _num(ipt.get(spec["plant"]))
            if op is not None:
                if spec["avail"] == "op":
                    row["avail"] = op
                else:
                    z = lambda v: v or 0.0   # noqa: E731
                    row["avail"] = (op + (z(row["stock"]) if spec["avail"] == "net_stock" else 0.0)
                                    - z(row["export_qty"]) - z(row["ps_ic"]) - z(row["ipt"]))
        elif kind == "subtotal":
            parts = [out[s["key"]] for s in ROWS if s["kind"] == "item" and s["plant"] == spec["plant"] and s["in_total"]]
            for c in SUM_COLS:
                row[c] = _sum([p[c] for p in parts])
            # Saleable Steel remark: the OP text, then every mill's remark of the plant in row order
            mills = [out[s["key"]]["remarks"] for s in ROWS if s["kind"] == "item" and s["plant"] == spec["plant"]]
            row["remarks_auto"] = "\n".join(x.strip() for x in [auto, *mills] if x and x.strip()) or None
            if not (typed.get("remarks") or "").strip():
                row["remarks"] = row["remarks_auto"]
        elif kind == "group":
            for c in SUM_COLS:
                vals = [(-1 if sign == "-" else 1, out[k][c]) for sign, k in spec["terms"] if out[k][c] is not None]
                row[c] = sum(s * v for s, v in vals) if vals else None
        out[key] = row
    return list(out.values())


def _ipt_by_plant(month: str) -> dict:
    """{plant: '000 T} of planned semis IPT leaving each plant."""
    with rconn.cursor() as cur:
        rows = ripts.month_value_rows(cur, month)
    out = {}
    for item, frm, _to, plan, *_ in rows:
        if item in IPT_SEMIS and plan:
            out[frm] = out.get(frm, 0.0) + float(plan) / 1000.0
    return out


def _cells(month: str) -> dict:
    import main   # lazy: main imports this module's router
    return main._op_cmp_cells(ALL_PLANTS, [month])


def generate(month: str, manual: dict | None = None) -> dict:
    """The report for a month; `manual` (rmt_avail_manual's shape) replaces the
    saved typed cells, for the form's unsaved preview."""
    if manual is None:
        manual = rmisc.rmt_avail_manual(month) or {}
    return {"month": month, "title": f"SAIL : Saleable Steel production plan and availability -{mon_label(month)}",
            "unit": "Unit:'000T", "rows": compute(_cells(month), _ipt_by_plant(month), manual)}


def mill_remarks_by_plant(manual: dict) -> dict:
    """{plant: the remarks typed on that plant's mill rows, in row order, one per
    line} from rmt_avail_manual()'s dict; blank remarks and the totals are left out.
    The RMT Production Plan's Saleable Steel remarks are mapped from this."""
    out = {}
    for spec in ROWS:
        if spec["kind"] != "item":
            continue
        text = ((manual.get(spec["key"]) or {}).get("remarks") or "").strip()
        if text:
            out.setdefault(spec["plant"], []).append(text)
    return {plant: "\n".join(parts) for plant, parts in out.items()}
