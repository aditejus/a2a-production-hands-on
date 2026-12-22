"""Every lecture runs with one command and matches its expected/ output (ids and timings masked)."""
import pytest

from tools_check import check, lectures


@pytest.mark.parametrize("script", lectures(), ids=lambda p: p.stem)
def test_lecture_matches_expected(script):
    assert check(script, quiet=True)
