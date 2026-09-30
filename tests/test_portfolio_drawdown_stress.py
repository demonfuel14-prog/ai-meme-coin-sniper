from python.advanced_backtest_models import (
    AdvancedBacktestConfig,
)
from python.position_portfolio_risk_config import (
    PositionPortfolioRiskConfig,
)
from python.portfolio_drawdown_stress import (
    PortfolioDrawdownScenario,
    PortfolioDrawdownStressRunner,
)


def row(timestamp, price):
    return {
        "timestamp": timestamp,
        "address": "token",
        "name": "Token",
        "symbol": "TOK",
        "price": price,
        "liquidity_usd": 50000,
        "volume_24h_usd": 60000,
        "buys_24h": 200,
        "sells_24h": 50,
    }


def test_drawdown_scenarios_preserve_order():
    scenarios = (
        PortfolioDrawdownScenario(
            "strict",
            5,
        ),
        PortfolioDrawdownScenario(
            "baseline",
            15,
        ),
    )

    result = PortfolioDrawdownStressRunner().run(
        dataset_id="drawdown-stress",
        rows=[
            row("2026-01-01T00:00:00Z", 1),
            row("2026-01-01T00:01:00Z", 0.90),
            row("2026-01-01T00:02:00Z", 1),
        ],
        backtest_config=AdvancedBacktestConfig(),
        base_portfolio_risk_config=(
            PositionPortfolioRiskConfig()
        ),
        scenarios=scenarios,
    )

    assert [
        item.scenario.name
        for item in result
    ] == [
        "strict",
        "baseline",
    ]


def test_runner_does_not_select_threshold():
    runner = PortfolioDrawdownStressRunner()

    assert not hasattr(runner, "best_threshold")
    assert not hasattr(runner, "select_best")
