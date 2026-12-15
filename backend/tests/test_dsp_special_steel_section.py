"""DSP Special Steel page: the Section column must come from the table's
lead columns, not from the column just before the wanted month's block.

mis0526.pdf printed Apr'26 and May'26 blocks side by side; the extractor took
the column before May's block -- April's DESP -- as the section, so May'26
was stored with sections 5971 / 18451 / 0 ... (same for 2020-05, 2024-11,
2025-06, 2025-12)."""
from excel_extractors.pdf_extractor_dsp import _parse_special_steel_table


def _table(two_months: bool):
    head = ["Product", "Quality/Grade", "Section", "Apr'26", "", ""]
    sub = ["", "", "", "ORDER", "PRODN", "DESP"]
    data = [
        ["CC BILLET", "SAIL TOWER Gr.6(V)/NB", "125 Sq.", "6717", "6000", "5971"],
        ["", "C20MMnC/500D", "125 Sq.", "20500", "19000", "18451"],
        ["CC Round", "CC ROUND 1875", "340", "475", "200", "123"],
    ]
    if two_months:
        head += ["May'26", "", ""]
        sub += ["ORDER", "PRODN", "DESP"]
        may = [["5618", "5300", "5166"], ["25722", "24000", "23963"], ["10", "9", "8"]]
        data = [r + m for r, m in zip(data, may)]
    return [head, sub] + data


def test_section_not_taken_from_previous_month_block():
    rows = _parse_special_steel_table(_table(True), 7, "MAY", "26")
    assert [(r["quality_grade"], r["section"], r["order_qty"], r["actual_despatch"]) for r in rows] == [
        ("SAIL TOWER Gr.6(V)/NB", "125 Sq.", 5618, 5166),
        ("C20MMnC/500D", "125 Sq.", 25722, 23963),
        ("CC ROUND 1875", "340", 10, 8),
    ]


def test_single_month_layout_unchanged():
    rows = _parse_special_steel_table(_table(False), 7, "APR", "26")
    assert [(r["section"], r["order_qty"]) for r in rows] == [("125 Sq.", 6717), ("125 Sq.", 20500), ("340", 475)]


def test_section_found_by_header_when_extra_lead_columns():
    # ~2016-17 layout: APP / Pro-rata columns between grade and section
    tbl = [
        ["Product", "Quality/Grade", "APP", "Section", "Apr'16", "", ""],
        ["", "", "", "", "ORDER", "PRODN", "DESP"],
        ["CC BILLET", "C20 HMn", "900", "125 Sq.", "800", "700", "650"],
    ]
    rows = _parse_special_steel_table(tbl, 7, "APR", "16")
    assert rows[0]["section"] == "125 Sq." and rows[0]["order_qty"] == 800


_HEAD = [["Product", "Quality/Grade", "Section", "May'20", "", ""],
         ["", "", "", "ORDER", "PRODN", "DESP"]]


def test_blank_product_block_takes_product_from_its_total():
    # mis1124.pdf: Structurals / TMT product cells came out blank, so their
    # rows inherited "CC Bloom"
    tbl = _HEAD + [
        ["CC Bloom", "SAIL TOWER Gr. 6 (AlK)", "210x160(V)/NB", "10", "9", "8"],
        ["Total CC Bloom", "", "", "10", "9", "8"],
        ["", "E 350 BR", "WPB/Channels", "20", "19", "18"],
        ["", "Total Structurals", "", "20", "19", "18"],
        ["", "Fe500D", "20/25 MM", "30", "29", "28"],
        ["Total TMT Bars", "", "", "30", "29", "28"],
    ]
    rows = [r for r in _parse_special_steel_table(tbl, 7, "MAY", "20") if r["status"] == "ok"]
    assert [(r["product"], r["quality_grade"]) for r in rows] == [
        ("CC Bloom", "SAIL TOWER Gr. 6 (AlK)"), ("Structurals", "E 350 BR"), ("TMT", "Fe500D")]


def test_blank_grade_after_subtotal_takes_grade_of_next_total():
    # mis0520.pdf rows 9-17
    tbl = _HEAD + [
        ["CC Bloom", "SAIL TOWER Gr. 6 (AlK)", "210x160(NB)", "500", "992", "494"],
        ["", "Total SAIL TOWER Gr. 6", "210/230/350", "500", "992", "494"],
        ["", "", "210x160(NB)", "4260", "4241", "4220"],
        ["", "", "230x160(NB)", "3392", "2423", "2665"],
        ["", "Total SAILTOWER Gr.6 (SiK)", "210/230", "7652", "6664", "6885"],
        ["Total CC Bloom", "", "", "8152", "7656", "7379"],
    ]
    rows = [r for r in _parse_special_steel_table(tbl, 7, "MAY", "20") if r["status"] == "ok"]
    assert [(r["quality_grade"], r["section"], r["order_qty"]) for r in rows] == [
        ("SAIL TOWER Gr. 6 (AlK)", "210x160(NB)", 500),
        ("SAILTOWER Gr.6 (SiK)", "210x160(NB)", 4260),
        ("SAILTOWER Gr.6 (SiK)", "230x160(NB)", 3392),
    ]


def test_unprinted_grade_repeating_a_key_is_kept_apart():
    # mis1124.pdf row 62: an unlabelled TMT line right after Fe500D 20/25 MM
    tbl = _HEAD + [
        ["TMT", "Fe500D", "20/25 MM", "16300", "11406", "12681"],
        ["", "", "20/25 MM", "15579", "15818", "14305"],
        ["Total TMT Bars", "", "", "31879", "27224", "26986"],
    ]
    rows = [r for r in _parse_special_steel_table(tbl, 7, "MAY", "20") if r["status"] == "ok"]
    assert [r["quality_grade"] for r in rows] == ["Fe500D", "Fe500D (grade not printed)"]
