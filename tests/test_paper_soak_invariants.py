from types import SimpleNamespace

from python.paper_soak_invariants import (
    check_paper_soak_invariants,
)


def make_result(**changes):
    values = {
        "rows_processed": 10,
        "windows_completed": 1,
        "windows_planned": 1,
        "window_results": (
            SimpleNamespace(index=0),
        ),
        "final_state": {
            "cash_usd": 100,
            "equity_usd": 100,
        },
    }

    values.update(changes)

    return SimpleNamespace(
        **values
    )


def test_valid_result_passes():
    report = check_paper_soak_invariants(
        make_result()
    )

    assert report.passed is True
    assert report.violations == ()


def test_invariants_detect_negative_cash():
    result = make_result(
        final_state={
            "cash_usd": -1,
            "equity_usd": 100,
        }
    )

    report = check_paper_soak_invariants(
        result
    )

    assert report.passed is False
    assert "negative_cash" in report.violations
