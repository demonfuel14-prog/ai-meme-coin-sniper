from python.stress_invariants import (
    check_stress_invariants,
)


def test_invariants_detect_negative_cash_and_exposure():
    report = check_stress_invariants(
        {
            "cash_usd": -1,
            "equity_usd": 100,
            "exposure_pct": 90,
        },
        max_exposure_pct=80,
    )

    assert report.passed is False

    assert (
        "cash_usd:negative"
        in report.violations
    )

    assert (
        "exposure_pct:limit"
        in report.violations
    )
