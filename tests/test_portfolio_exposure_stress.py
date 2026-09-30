from python.advanced_backtest_models import (
    AdvancedBacktestConfig,
)
from python.position_portfolio_risk_config import (
    PositionPortfolioRiskConfig,
)
from python.portfolio_exposure_stress import (
    PortfolioExposureScenario,
    PortfolioExposureStressRunner,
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


def test_scenarios_preserve_caller_order():
    scenarios = (
        PortfolioExposureScenario(
            "baseline",
        ),
        PortfolioExposureScenario(
            "tighter",
            max_single_position_pct_equity=10,
            max_gross_exposure_pct_equity=40,
        ),
    )

    result = PortfolioExposureStressRunner().run(
        dataset_id="phase11-stress",
        rows=[
            row("2026-01-01T00:00:00Z"),
            row("2026-01-01T00:01:00Z"),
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
        "baseline",
        "tighter",
    ]


def test_no_automatic_selection_api():
    runner = PortfolioExposureStressRunner()

    assert not hasattr(runner, "select_best")
    assert not hasattr(runner, "recommend")
    assert not hasattr(runner, "promote")
