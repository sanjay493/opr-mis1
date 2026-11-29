"""isp_technopara_extractor._eval_row_expression: the map's row arithmetic,
evaluated without eval()."""
import pytest

from techno_project.isp_technopara_extractor import _eval_row_expression

CELLS = {5: 10.0, 6: 20.0, 8: 4.0, 17: 9.0}


def _row(r):
    return CELLS.get(r, 0.0)


@pytest.mark.parametrize("expr, want", [
    ("5+6", 30.0), ("17/8", 2.25), ("(5+6)/days", 1.0), ("5/days", 10 / 30),
    ("-5+6", 10.0), ("5*6-6", 180.0),
])
def test_arithmetic(expr, want):
    assert _eval_row_expression(expr, _row, 30.0) == pytest.approx(want)


def test_days_is_never_a_row():
    # The old text substitution turned days=30.0 into "30.0" and read its
    # trailing 0 as row 0; only the 5 here may be looked up.
    seen = []
    _eval_row_expression("5/days", lambda r: seen.append(r) or 1.0, 31.0)
    assert seen == [5]


@pytest.mark.parametrize("expr", [
    "__import__('os').system('echo hi')", "open('x')", "(5).real", "5**6", "5.5+6", "True+5", "x+5",
])
def test_rejects_anything_but_rows_days_and_arithmetic(expr):
    with pytest.raises((ValueError, SyntaxError)):
        _eval_row_expression(expr, _row, 30.0)
