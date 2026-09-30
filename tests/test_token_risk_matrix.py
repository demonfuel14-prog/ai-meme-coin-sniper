from python.advanced_backtest_models import AdvancedBacktestConfig
from python.token_risk_config import TokenRiskConfig
from python.token_risk_matrix import (
    TokenRiskScenario,
    TokenRiskScenarioRunner,
)


def row(timestamp):
    return {
        "timestamp": timestamp,
        "address": "token",
        "name": "Token",
        "symbol": "TOK",
        "price": 1,
        "liquidity_usd": 20000,
        "volume_24h_usd": 60000,
        "buys_24h": 200,
        "sells_24h": 50,
    }


def test_scenarios_preserve_caller_order():
    scenarios = (
        TokenRiskScenario("baseline"),
        TokenRiskScenario(
            "higher-liquidity-warning",
            liquidity_warning_usd=25000,
        ),
    )

    result = TokenRiskScenarioRunner().run(
        dataset_id="matrix",
        rows=[
            row("2026-01-01T00:00:00Z"),
            row("2026-01-01T00:01:00Z"),
        ],
        backtest_config=AdvancedBacktestConfig(),
        base_risk_config=TokenRiskConfig(),
        scenarios=scenarios,
    )

    assert [item.scenario.name for item in result] == [
        "baseline",
        "higher-liquidity-warning",
    ]


def test_runner_has_no_selection_api():
    runner = TokenRiskScenarioRunner()

    assert not hasattr(runner, "select_best")
    assert not hasattr(runner, "promote")
