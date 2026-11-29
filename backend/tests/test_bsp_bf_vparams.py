"""BSP BF V.PARAMETERS extractor: plant BSP keys, month rows, till-month (Yearly row / computed)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "techno_project"))

DIR = Path("G:/My Drive/Report_format/Monthly/BSP")
OCT = DIR / "V.PARAMETERS ( 2026-27)NEW WITH CDI-1Oct'26.xls"


@pytest.mark.skipif(not OCT.exists(), reason="source workbook not available on this machine")
def test_oct26_month_and_till_month():
    from bsp_bf_technopara_extractor import BspBfTechnoExtractor
    ex = BspBfTechnoExtractor(str(OCT), "2026-10")
    recs = {r["unit"]: r["techno_json"] for r in ex.extract()}
    assert ex.warnings == []
    assert set(recs) == {"BF-4", "BF-6", "BF-7", "BF-8", "BF_Shop"}  # BF-5 shut -> skipped
    bf4 = recs["BF-4"]
    assert bf4["month"]["production"] == 54205
    # CDI block's prior-FY row is mislabelled "APR.'26": real April row must win
    assert abs(bf4["month"]["cdi"] - 82.885) < 0.001
    # latest month of the file -> till-month = the block's Yearly row (CDI row 143, O2 row 244)
    assert abs(bf4["till_month"]["cdi"] - 91.45) < 0.01
    assert abs(bf4["till_month"]["o2_enrichment"] - 2.1954) < 0.001
    assert bf4["till_month"]["production"] == 72218 + 78012 + 74498 + 73406 + 61876 + 30702 + 54205
    # earlier month of the same file -> computed (Yearly row includes Oct), HM-weighted
    sep = {r["unit"]: r["techno_json"] for r in BspBfTechnoExtractor(str(OCT), "2026-09").extract()}
    assert sep["BF-4"]["till_month"]["production"] == 72218 + 78012 + 74498 + 73406 + 61876 + 30702
    assert abs(sep["BF-4"]["till_month"]["o2_enrichment"] - 2.2928) < 0.001


@pytest.mark.skipif(not OCT.exists(), reason="source workbook not available on this machine")
def test_oct26_tap_duration_and_six_year_fe():
    from bsp_bf_technopara_extractor import BspBfTechnoExtractor
    recs = {r["unit"]: r["techno_json"] for r in BspBfTechnoExtractor(str(OCT), "2026-10").extract()}
    # FOR GM rows 556-568, % of day -> decimal hrs (x 24 / 100): BF-8 OCT 152.084 %
    assert abs(recs["BF-8"]["month"]["tapping_duration"] - 152.084 * 0.24) < 0.001
    assert abs(recs["BF-8"]["till_month"]["tapping_duration"] - 150.941 * 0.24) < 0.001  # Yearly row 568
    # Six Year V.P.: Sinter Fe (B720-B732), Lump Ore Fe (B786-B798), Pellet Fe (J778-J790), BF-8 + BF_Shop only
    for u in ("BF-8", "BF_Shop"):
        m, t = recs[u]["month"], recs[u]["till_month"]
        assert (round(m["tfe_in_sinter"], 3), round(t["tfe_in_sinter"], 3)) == (53.337, 51.284)
        assert (round(m["lump_ore_fe"], 3), round(t["lump_ore_fe"], 3)) == (61.538, 61.612)
        assert (round(m["pellet_fe"], 3), round(t["pellet_fe"], 3)) == (60.79, 60.924)
    assert "tfe_in_sinter" not in recs["BF-4"]["month"]
