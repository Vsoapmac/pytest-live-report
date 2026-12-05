import pytest

from pytest_live_report import live_report


def test_addition() -> None:
    live_report.log("2 + 2 =", 2 + 2)
    assert 2 + 2 == 4


def test_intentional_failure() -> None:
    assert 2 * 3 == 7


@pytest.mark.skip(reason="Demonstrate a skipped test")
def test_skipped() -> None:
    pass
