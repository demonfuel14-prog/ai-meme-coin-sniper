from python.advanced_backtest_models import (
    AdvancedBacktestConfig,
)
from python.portfolio_risk_comparison import (
    PortfolioRiskComparisonRunner,
)


def row(timestamp):
    return {
        "timestamp": timestamp,
        "address": "token",
        "name": "Token",
        "symbol": "TOK",
        "price": 1,
        "liquidity_usd": 50000,
        "volume_24h_usd": 60000,
        "buys_24h": 200,
        "sells_24h": 50,
    }


def test_comparison_is_descriptive_only():
    result = PortfolioRiskComparisonRunner().run(
        dataset_id="phase11-comparison",
        rows=[
            row("2026-01-01T00:00:00Z"),
            row("2026-01-01T00:01:00Z"),
        ],
        config=AdvancedBacktestConfig(),
    )

    assert not hasattr(result, "winner")
    assert not hasattr(result, "recommendation")
    assert not hasattr(result, "selected_config")


def test_comparison_is_deterministic():
    kwargs = dict(
        dataset_id="phase11-comparison",
        rows=[
            row("2026-01-01T00:00:00Z"),
            row("2026-01-01T00:01:00Z"),
        ],
        config=AdvancedBacktestConfig(),
    )

    runner = PortfolioRiskComparisonRunner()

    assert runner.run(**kwargs) == runner.run(**kwargs)
