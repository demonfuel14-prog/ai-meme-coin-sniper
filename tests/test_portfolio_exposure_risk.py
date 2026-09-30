from python.position_portfolio_risk_config import (
    PositionPortfolioRiskConfig,
)
from python.position_portfolio_risk_models import (
    PortfolioRiskSnapshot,
)
from python.portfolio_exposure_risk import (
    calculate_exposure_caps,
)


def snapshot(gross=200):
    return PortfolioRiskSnapshot(
        cash_usd=800,
        equity_usd=1000,
        gross_exposure_usd=gross,
        gross_exposure_pct_equity=gross / 10,
        cash_reserve_pct_equity=80,
        open_positions=1,
        peak_equity_usd=1000,
        drawdown_usd=0,
        drawdown_pct=0,
    )


def test_single_position_cap():
    caps = calculate_exposure_caps(snapshot())

    assert caps.single_position_cap_usd == 200


def test_gross_remaining_cap():
    caps = calculate_exposure_caps(snapshot(gross=500))

    assert caps.gross_remaining_cap_usd == 100


def test_zero_remaining_when_at_limit():
    caps = calculate_exposure_caps(snapshot(gross=600))

    assert caps.gross_remaining_cap_usd == 0


def test_custom_limits():
    config = PositionPortfolioRiskConfig(
        max_single_position_pct_equity=10,
        max_gross_exposure_pct_equity=40,
    )

    caps = calculate_exposure_caps(
        snapshot(gross=100),
        config,
    )

    assert caps.single_position_cap_usd == 100
    assert caps.gross_remaining_cap_usd == 300
