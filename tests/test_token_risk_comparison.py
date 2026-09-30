from python.advanced_backtest_models import AdvancedBacktestConfig
from python.token_risk_comparison import TokenRiskComparisonRunner


def row(timestamp, liquidity):
    return {
        "timestamp": timestamp,
        "address": "token",
        "name": "Token",
        "symbol": "TOK",
        "price": 1,
        "liquidity_usd": liquidity,
        "volume_24h_usd": 60000,
        "buys_24h": 200,
        "sells_24h": 50,
    }


def test_comparison_is_descriptive_only():
    result = TokenRiskComparisonRunner().run(
        dataset_id="comparison",
        rows=[
            row("2026-01-01T00:00:00Z", 1000),
            row("2026-01-01T00:01:00Z", 1000),
        ],
        config=AdvancedBacktestConfig(),
    )

    assert not hasattr(result, "winner")
    assert not hasattr(result, "recommendation")


def test_comparison_is_deterministic():
    kwargs = dict(
        dataset_id="comparison",
        rows=[
            row("2026-01-01T00:00:00Z", 50000),
            row("2026-01-01T00:01:00Z", 50000),
        ],
        config=AdvancedBacktestConfig(),
    )

    runner = TokenRiskComparisonRunner()

    assert runner.run(**kwargs) == runner.run(**kwargs)
