"""RMT Availability report: repo.misc rmt_avail_manual / save_rmt_avail_manual
and rmt_avail's row mapping and calculation."""
from repo import conn as rc
from repo import misc as rmisc


def _n():
    with rc.cursor() as cur:
        cur.execute("SELECT n FROM data_version WHERE id = 1")
        return cur.fetchone()[0]


def _row(key, **kw):
    return {"row_key": key, "export_qty": None, "ps_ic": None, "stock": None,
            "app_typed": None, "op_typed": None, "remarks": None, **kw}


def test_save_read_replace(mysql_db):
    assert rmisc.rmt_avail_manual("2026-11") is None
    n0 = _n()
    rmisc.save_rmt_avail_manual("2026-11", [
        _row("BSP.wire_rods", ps_ic=3, export_qty=0, remarks="**UTS-90**"),
        _row("BSL.semis", op_typed=60.5)], "a@sail.in")
    assert _n() > n0
    m = rmisc.rmt_avail_manual("2026-11")
    assert m["BSP.wire_rods"]["ps_ic"] == 3 and m["BSP.wire_rods"]["export_qty"] == 0   # 0 kept as 0
    assert m["BSP.wire_rods"]["stock"] is None and m["BSL.semis"]["op_typed"] == 60.5
    rmisc.save_rmt_avail_manual("2026-11", [_row("BSP.mm", ps_ic=4)], None)
    assert list(rmisc.rmt_avail_manual("2026-11")) == ["BSP.mm"]
    rmisc.save_rmt_avail_manual("2026-11", [], None)
    assert rmisc.rmt_avail_manual("2026-11") is None
