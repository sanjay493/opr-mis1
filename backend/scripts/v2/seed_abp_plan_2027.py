"""Starting ABP 2027-28 versions (abp_plan.STARTING, the workbook "ABP 27-28 R-1").
Run once after migrate_add_abp_plan.sql, from backend/:

    venv/Scripts/python.exe scripts/v2/seed_abp_plan_2027.py

A plant that already has a 2027-28 version is left alone, so a second run adds nothing."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import abp_plan as ap
from app_actual_trend import fy_label
from repo import misc as rmisc

FY = 2027


def main():
    have = {r["plant"] for r in rmisc.abp_plan_rows(fy_label(FY))}
    for plant in ap.PLANTS:
        if plant in have:
            print(f"{plant}: already has versions, skipped")
            continue
        for name, note, inputs in ap.starting_versions(plant, FY):
            rmisc.create_abp_plan(plant, fy_label(FY), name, note or None,
                                  json.dumps(ap.validate(plant, FY, inputs)), "workbook")
            print(f"{plant}: {name}")


if __name__ == "__main__":
    main()
