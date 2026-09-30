from python.paper_soak_risk_monitor import (
    observe_paper_risk,
)


def test_normal_risk_state_passes():
    result = observe_paper_risk(
        cash_usd=500,
        equity_usd=1000,
        exposure_pct=50,
        max_exposure_pct=60,
    )

    assert result.passed is True


def test_risk_monitor_detects_exposure_breach():
    result = observe_paper_risk(
        cash_usd=200,
        equity_usd=1000,
        exposure_pct=80,
        max_exposure_pct=60,
    )

    assert result.passed is False
    assert (
        "EXPOSURE_LIMIT"
        in result.violations
    )


def test_risk_monitor_detects_negative_cash():
    result = observe_paper_risk(
        cash_usd=-1,
        equity_usd=1000,
        exposure_pct=50,
        max_exposure_pct=60,
    )

    assert result.passed is False
    assert (
        "NEGATIVE_CASH"
        in result.violations
    )
