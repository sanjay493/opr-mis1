"""page_special_steel_physical._ipt_same_item: requirement item vs ipt_monthly item."""
from page_special_steel_physical import _ipt_same_item


def test_matches_plural_and_reordered_words():
    assert _ipt_same_item("CC Bloom", "CC Blooms")
    assert _ipt_same_item("Spade / Jackal / SAILRATH/2PI Slabs", "Spade/ 2Pi / Jackal Slabs")


def test_rejects_other_materials():
    assert not _ipt_same_item("CC Bloom", "CC Billets (105 sq mm)")
    assert not _ipt_same_item("BRC Bloom", "CC Blooms")
    assert not _ipt_same_item("Spade / Jackal / SAILRATH/2PI Slabs", "CC Slabs")
    assert not _ipt_same_item("", "CC Slabs")
