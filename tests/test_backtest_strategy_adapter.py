from copy import deepcopy

from python.backtest_strategy_adapter import HistoricalStrategyAdapter


def row(**updates):
    value = {
        "liquidity_usd": 20000.0,
        "volume_24h_usd": 60000.0,
        "buys_24h": 200,
        "sells_24h": 50,
    }
    value.update(updates)
    return value


def test_adapter_uses_real_strategy_score():
    result = HistoricalStrategyAdapter().evaluate(
        row(),
        score_threshold=65,
    )
    assert result.score == 80
    assert result.passes_entry is True


def test_strategy_rejection_is_preserved():
    result = HistoricalStrategyAdapter().evaluate(
        row(buys_24h=50, sells_24h=100),
        score_threshold=65,
    )
    assert result.score == 0
    assert result.passes_entry is False


def test_adapter_does_not_mutate_observation():
    value = row()
    before = deepcopy(value)
    HistoricalStrategyAdapter().evaluate(value, score_threshold=65)
    assert value == before


def test_adapter_is_deterministic():
    adapter = HistoricalStrategyAdapter()
    first = adapter.evaluate(row(), score_threshold=65)
    second = adapter.evaluate(row(), score_threshold=65)
    assert first == second