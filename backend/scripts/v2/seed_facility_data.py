"""Moves the fixed furnace / steel shop data to its single home in the database:
working volume -> bf_benchmark_sail_meta (Data Entry > Large BF Benchmarking),
installed capacity -> item_capacity (Data Entry > Annual Capacity).
From backend/, adding --apply to write:

    venv/Scripts/python.exe scripts/v2/seed_facility_data.py
    venv/Scripts/python.exe scripts/v2/seed_facility_data.py --strip-versions

The first adds what is missing and changes no existing value, so a second run
adds nothing. --strip-versions drops the old copies from the saved ABP plan
versions: run it only after the backend is restarted on the code that reads
the database, as the older code needs them."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import abp_plan as ap
from repo import capacity as rcap
from repo import conn as rc
from repo import misc as rmisc

# m3: those bf_report_config.json held (BSP BF-7: 2105, as in the database and the ABP workbook)
WORKING_VOLUME = {
    "BSP": {"BF-1": 886, "BF-2": 886, "BF-3": 886, "BF-4": 1491, "BF-5": 1491, "BF-6": 1491, "BF-7": 2105, "BF-8": 3445},
    "DSP": {"BF-2": 1204, "BF-3": 1204, "BF-4": 1539},
    "RSP": {"BF-1": 1491, "BF-2": 995, "BF-3": 995, "BF-4": 1448, "BF-5": 3470},
    "BSL": {"BF-1": 1758, "BF-2": 2250, "BF-3": 1758, "BF-4": 1758, "BF-5": 1758},
    "ISP": {"BF-2": 465, "BF-5": 3551},
}
# '000 T/yr, from the workbook "ABP 27-28 R-1". A plant's only furnace or shop
# is the plant's own Hot Metal / Crude Steel entry, so it is not listed.
CAPACITY = {
    "BSP": {"BF#4": 945, "BF#5": 945, "BF#6": 945, "BF#7": 1575, "BF#8": 2810, "SMS-2": 3000, "SMS-3": 3747},
    "DSP": {"BF#2": 770, "BF#3": 805, "BF#4": 825},
    "RSP": {"BF#1": 1015, "BF#4": 712, "BF#5": 2773, "SMS-1": 500, "SMS-2": 3300},
    "BSL": {"BF#1": 1050, "BF#2": 1570, "BF#3": 1050, "BF#4": 1050, "BF#5": 1050, "SMS-1": 1260, "SMS-2": 3750},
}
FROM_MONTH = "2000-04"      # as the mills' installed entries
REASON = "Installed capacity, from the workbook ABP 27-28 R-1"


def seed(apply, say=print):
    with rc.cursor() as cur:
        have = {(p, u) for p, u, v in rmisc.bf_sail_working_volume_rows(cur) if v is not None}
    for plant, units in WORKING_VOLUME.items():
        for unit, wv in units.items():
            if (plant, unit) in have:
                continue
            say(f"working volume {plant} {unit}: {wv}")
            if apply:
                with rc.tx() as cur:
                    rmisc.upsert_bf_sail_meta(cur, plant, unit, wv, datetime.now(timezone.utc).isoformat())
    stored = {(e["plant_name"], e["item_name"]) for e in rcap.list_capacity_entries() if e["capacity_type"] == "installed"}
    for plant, items in CAPACITY.items():
        for item, cap in items.items():
            if (plant, item) in stored:
                continue
            say(f"installed capacity {plant} {item}: {cap}")
            if apply:
                rcap.save_capacity_entry_of_type("installed", plant, item, FROM_MONTH, cap, REASON, "workbook")


def strip_versions(apply, say=print):
    for fy in rmisc.abp_plan_fys():
        for row in rmisc.abp_plan_rows(fy):
            inputs = json.loads(row["inputs"])
            clean = ap.validate(row["plant"], int(fy[:4]), inputs)
            if clean == inputs:
                continue
            say(f"{row['plant']} {fy} {row['name']}: old copies dropped")
            if apply and not rmisc.save_abp_plan(row["id"], row["name"], row["note"], json.dumps(clean),
                                                 row["updated_at"], row["updated_by"]):
                say("  skipped: someone saved it meanwhile; run again")


if __name__ == "__main__":
    write = "--apply" in sys.argv
    (strip_versions if "--strip-versions" in sys.argv else seed)(write)
    print("Done." if write else "Nothing written: add --apply.")
