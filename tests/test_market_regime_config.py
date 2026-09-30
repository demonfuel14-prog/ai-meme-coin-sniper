import pytest

from python.market_regime_config import MarketRegimeConfig


def test_defaults_are_valid():
    config = MarketRegimeConfig()
    assert config.lookback_observations == 12
    assert config.minimum_history == 3


def test_minimum_history_cannot_exceed_lookback():
    with pytest.raises(ValueError):
        MarketRegimeConfig(
            lookback_observations=4,
            minimum_history=5,
        )


def test_volatility_threshold_order_is_validated():
    with pytest.raises(ValueError):
        MarketRegimeConfig(
            volatility_low_max_pct=10,
            volatility_high_min_pct=5,
        )


def test_config_serializes_deterministically():
    first = MarketRegimeConfig().to_dict()
    second = MarketRegimeConfig().to_dict()
    assert first == second
