"""api_capacity validation: a mill item is accepted only for its own plant, and
0 (shut down) is a valid capacity. No DB: the repo write is stubbed."""
from fastapi import FastAPI
from fastapi.testclient import TestClient

import api_capacity as api


def _client(monkeypatch, saved):
    monkeypatch.setattr(api.rcap, "save_capacity_entry_of_type", lambda **kw: saved.append(kw) or 1)
    app = FastAPI()
    app.include_router(api.router)
    return TestClient(app)


def _post(tc, plant, item, cap, capacity_type=None):
    body = {"plant": plant, "item": item, "effective_month": "2026-04", "annual_capacity": cap, "reason": "t"}
    if capacity_type:
        body["capacity_type"] = capacity_type
    return tc.post("/api/capacity", json=body)


def test_furnaces_and_shops_are_listed_where_the_plant_has_several():
    assert {"item": "BF#8", "label": "BF-8"} in api.UNIT_ITEMS["BSP"]
    assert {"item": "SMS-2", "label": "SMS-2"} in api.UNIT_ITEMS["BSL"]
    assert api.UNIT_ITEMS["ISP"] == []          # its only furnace and shop are the plant's own entries
    api._validate_plant_item("RSP", "BF#5")


def test_mill_items_follow_the_mill_list():
    assert {"item": "PLATEMILL", "label": "PM"} in api.MILL_ITEMS["BSP"]
    assert {"item": "HSM-2 HR Coil (Sale)", "label": "HSM-2(Coils/Plts/shts)"} in api.MILL_ITEMS["RSP"]
    assert all(m["item"] for ms in api.MILL_ITEMS.values() for m in ms)   # item-less mills left out


def test_mill_capacity_only_for_its_plant_and_zero_allowed(monkeypatch):
    saved = []
    tc = _client(monkeypatch, saved)
    assert _post(tc, "DSP", "SM", 0).status_code == 200            # decommissioned
    assert _post(tc, "BSP", "PLATEMILL", 1000).status_code == 200
    assert _post(tc, "ISP", "PLATEMILL", 1000).status_code == 400   # BSP's mill
    assert _post(tc, "BSP", "Hot Metal", -1).status_code == 400
    assert [s["item"] for s in saved] == ["SM", "PLATEMILL"]


def test_capacity_type_defaults_to_operating_and_is_validated(monkeypatch):
    saved = []
    tc = _client(monkeypatch, saved)
    assert _post(tc, "BSP", "PLATEMILL", 1000).status_code == 200
    assert _post(tc, "BSP", "PLATEMILL", 1300, "installed").status_code == 200
    assert _post(tc, "BSP", "PLATEMILL", 1300, "design").status_code == 400
    assert [s["capacity_type"] for s in saved] == ["operating", "installed"]
