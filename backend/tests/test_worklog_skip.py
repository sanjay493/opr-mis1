"""Work log "not required" jobs: repo.ops worklog_job_skip functions and the API."""
import asyncio

import dbengine
from repo import ops as rop

NOW = "2026-12-03T10:00:00.000001"


def _run(fn):
    conn = dbengine.connect()
    try:
        out = fn(conn)
        conn.commit()
        return out
    finally:
        conn.close()


def test_skip_add_read_remove(mysql_db):
    long_label = "Input for D.O. letter " + "x" * 600      # longer than any key column
    _run(lambda c: rop.insert_worklog_skip(c, "2026-12", "IPT plan for Nov'26 issued", NOW))
    _run(lambda c: rop.insert_worklog_skip(c, "2026-12", long_label, NOW))
    _run(lambda c: rop.insert_worklog_skip(c, "2026-12", long_label, NOW))     # idempotent
    assert sorted(_run(lambda c: rop.worklog_skip_rows(c, "2026-12"))) == sorted(
        ["IPT plan for Nov'26 issued", long_label])
    assert _run(lambda c: rop.worklog_skip_rows(c, "2027-01")) == []

    assert _run(lambda c: rop.delete_worklog_skip(c, "2026-12", long_label)).rowcount == 1
    assert _run(lambda c: rop.worklog_skip_rows(c, "2026-12")) == ["IPT plan for Nov'26 issued"]


def test_skip_api(mysql_db):
    import api_worklog as api

    body = api.SkipRequest(month="2026-12", job_label="Final OMI Publication")
    asyncio.run(api.add_skip(body))
    assert asyncio.run(api.list_skips("2026-12"))["job_labels"] == ["Final OMI Publication"]
    asyncio.run(api.remove_skip(body))
    assert asyncio.run(api.list_skips("2026-12"))["job_labels"] == []
