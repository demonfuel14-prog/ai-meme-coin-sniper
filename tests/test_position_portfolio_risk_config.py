import pytest

from python.position_portfolio_risk_config import (
    PositionPortfolioRiskConfig,
)


def test_defaults_are_valid():
    config = PositionPortfolioRiskConfig()

    assert config.max_single_position_pct_equity == 20.0
    assert config.max_gross_exposure_pct_equity == 60.0
    assert config.min_cash_reserve_pct_equity == 20.0
    assert config.max_loss_budget_pct_equity == 2.0
    assert config.max_portfolio_drawdown_pct == 15.0


def test_single_position_cannot_exceed_gross_limit():
    with pytest.raises(ValueError):
        PositionPortfolioRiskConfig(
            max_single_position_pct_equity=70,
            max_gross_exposure_pct_equity=60,
        )


def test_gross_exposure_cannot_exceed_one_hundred_percent():
    with pytest.raises(ValueError):
        PositionPortfolioRiskConfig(
            max_gross_exposure_pct_equity=110,
        )


def test_drawdown_must_be_valid():
    with pytest.raises(ValueError):
        PositionPortfolioRiskConfig(
            max_portfolio_drawdown_pct=100,
        )


def test_serialization_is_deterministic():
    assert (
        PositionPortfolioRiskConfig().to_dict()
        == PositionPortfolioRiskConfig().to_dict()
    )
