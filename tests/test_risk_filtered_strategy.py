from types import SimpleNamespace

from python.risk_filtered_strategy import RiskFilteredStrategyAdapter


class FakeStrategy:
    def evaluate(self, row, *, score_threshold):
        return SimpleNamespace(
            score=80,
            passes_entry=True,
        )


def row(liquidity):
    return {
        "timestamp": "2026-01-01T00:00:00Z",
        "address": "token",
        "name": "Token",
        "symbol": "TOK",
        "price": 1,
        "liquidity_usd": liquidity,
        "volume_24h_usd": 60000,
        "buys_24h": 200,
        "sells_24h": 50,
    }


def test_risk_can_block_strategy_pass():
    adapter = RiskFilteredStrategyAdapter(
        base_strategy=FakeStrategy()
    )

    signal = adapter.evaluate(
        row(1000),
        score_threshold=65,
    )

    assert signal.base_signal.passes_entry
    assert not signal.passes_entry


def test_safe_observation_preserves_strategy_pass():
    adapter = RiskFilteredStrategyAdapter(
        base_strategy=FakeStrategy()
    )

    assert adapter.evaluate(
        row(50000),
        score_threshold=65,
    ).passes_entry
