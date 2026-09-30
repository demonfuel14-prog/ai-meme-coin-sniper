import pytest

from python.advanced_backtest_models import AdvancedBacktestConfig


def test_canonical_defaults():
    config = AdvancedBacktestConfig()
    assert config.starting_balance_usd == 1000.0
    assert config.position_size_usd == 100.0
    assert config.score_threshold == 65
    assert config.stop_loss_pct == 7.5
    assert config.take_profit_pct == 20.0
    assert config.simulation_seed == 0
    assert config.max_open_positions == 1


def test_strategy_registry_validates_candidate_parameters():
    config = AdvancedBacktestConfig(
        score_threshold=70,
        stop_loss_pct=10.0,
        take_profit_pct=25.0,
    )
    assert config.score_threshold == 70
    assert config.stop_loss_pct == 10.0
    assert config.take_profit_pct == 25.0


@pytest.mark.parametrize("value", [0, -1, float("inf"), float("nan")])
def test_invalid_starting_balance_fails_closed(value):
    with pytest.raises(ValueError):
        AdvancedBacktestConfig(starting_balance_usd=value)


def test_position_size_cannot_exceed_balance():
    with pytest.raises(ValueError):
        AdvancedBacktestConfig(
            starting_balance_usd=50,
            position_size_usd=100,
        )


def test_config_is_deterministic():
    assert AdvancedBacktestConfig().to_dict() == AdvancedBacktestConfig().to_dict()