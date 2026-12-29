"""A4 landscape, one-page PDF of the RMT "Saleable Steel production plan and
availability" report (rmt_avail.generate). Not part of the layout-guarded
monthly report. Colours come from colors_config.json (the RMT plan PDF's keys);
a sheet taller than the page is zoomed out to fit (_FIT_JS below)."""
from html import escape

from plant_performance_pdf import _fonts
from rmt_plan_pdf import _MARGIN, _PRINT_H, _PRINT_W, rich

# Zoom the sheet out until it fits one page, widening it by the same factor so the
# table still spans the printable width (a plain zoom would leave it narrower).
_FIT_JS = """([w, h]) => {
    const s = document.querySelector('.sheet');
    const k = Math.min(1, Math.floor(h / s.getBoundingClientRect().height * 970) / 1000);
    s.style.zoom = k;
    s.style.width = (w / k) + 'px';
    return Math.round(k * 100);
}"""


def num(v) -> str:
    """'000 T with one decimal, as the sheet shows (blank when there is no value)."""
    return "" if v is None else f"{v:,.1f}"


def build_html(data: dict, colors: dict) -> str:
    def c(k, dflt):  # defaults mirror colors_loader._DEFAULTS
        return colors.get(k, dflt)
    blk = c("border_black", "#000000")
    rows = []
    for r in data["rows"]:
        kind = r["kind"]
        label = escape(r["label"])
        remarks = rich(r["remarks"])   # **bold** / [blue]…[/blue] marks as the RMT plan prints them
        if kind == "plant":
            rows.append(f'<tr class="plant"><td class="it">{label}</td>{"<td></td>" * 7}<td class="rm">{remarks}</td></tr>')
            continue
        cells = "".join(f'<td class="n {cls}">{num(r[k])}</td>' for k, cls in
                        (("app", "app"), ("op", "op"), ("avail", ""), ("export_qty", ""), ("ps_ic", ""),
                         ("ipt", ""), ("stock", "")))
        rows.append(f'<tr class="{kind}"><td class="it">{label}</td>{cells}<td class="rm">{remarks}</td></tr>')
    head = ("<thead><tr><th class='it'>ITEM</th><th class='app'>APP</th><th class='op'>Operating<br>Plan</th>"
            "<th>Availability for<br>Home sales</th><th>Export</th><th>PS+IC</th><th>IPT</th>"
            "<th>Stock avail<br>for Sales</th><th class='rm'>Remarks</th></tr></thead>")
    cols = ('<colgroup><col style="width:17%">' + '<col style="width:6.5%">' * 7 + '<col></colgroup>')
    css = f"""
  {_fonts()}
  @page {{ size: A4 landscape; margin: 8mm; }}
  body {{ font-family: 'IBM Plex Sans', Arial, sans-serif; margin: 0; color: {c("text_black", "#000000")};
         -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
  .sheet {{ width: {_PRINT_W}px; }}
  .hd {{ display: flex; justify-content: space-between; align-items: flex-end; margin-bottom: 4px; }}
  h1 {{ font-size: 13pt; font-weight: 700; margin: 0; }}
  .unit {{ font-size: 8pt; }}
  table {{ width: 100%; table-layout: fixed; border-collapse: collapse; }}
  th, td {{ border: 1px solid {blk}; padding: 1px 3px; line-height: 1.12; font-size: 7.6pt; }}
  th {{ font-weight: 700; text-align: center; background: {c("rmt_header_bg", "#E2E8F0")}; }}
  td.n {{ text-align: right; white-space: nowrap; }}
  td.it {{ font-weight: 600; }}
  td.rm {{ font-size: 6.8pt; text-align: left; }}
  th.app, td.app {{ background: {c("perf_app_bg", "#FFF2CC")}; }}
  th.op, td.op {{ background: {c("rmt_op_bg", "#DDEBF7")}; }}
  .rk-blue {{ color: {c("rmt_remark_blue", "#0070C0")}; }}
  .rk-red {{ color: {c("rmt_remark_red", "#FF0000")}; }}
  .rk-brown {{ color: {c("rmt_remark_brown", "#B7410E")}; }}
  tr.plant td {{ font-weight: 700; background: {c("rmt_header_bg", "#E2E8F0")}; }}
  tr.subtotal td, tr.group td {{ font-weight: 700; }}
"""
    body = (f'<section class="sheet"><div class="hd"><h1>{escape(data["title"])}</h1>'
            f'<span class="unit">{escape(data["unit"])}</span></div>'
            f'<table>{cols}{head}<tbody>{"".join(rows)}</tbody></table></section>')
    return f'<!doctype html><html><head><meta charset="utf-8"><style>{css}</style></head><body>{body}</body></html>'


def render_pdf(data: dict, colors: dict) -> bytes:
    """Synchronous -- call from a plain `def` route (FastAPI threadpool)."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": _PRINT_W, "height": 800})
        page.emulate_media(media="print")
        page.set_content(build_html(data, colors), wait_until="load")
        page.evaluate("document.fonts.ready.then(() => true)")
        page.evaluate(_FIT_JS, [_PRINT_W, _PRINT_H])
        pdf = page.pdf(format="A4", landscape=True, print_background=True, margin=_MARGIN)
        browser.close()
    return pdf
