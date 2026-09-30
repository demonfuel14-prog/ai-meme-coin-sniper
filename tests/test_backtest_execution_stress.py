from python.advanced_backtest_models import AdvancedBacktestConfig
from python.backtest_execution_stress import (
    ExecutionStressMatrix,
    ExecutionStressScenario,
)


def row(timestamp, price):
    return {
        "timestamp": timestamp,
        "address": "token",
        "name": "Token",
        "symbol": "TOK",
        "price": price,
        "liquidity_usd": 50000.0,
        "volume_24h_usd": 60000.0,
        "buys_24h": 200,
        "sells_24h": 50,
    }


def test_matrix_preserves_scenario_order():
    scenarios = (
        ExecutionStressScenario("baseline"),
        ExecutionStressScenario(
            "low-liquidity",
            liquidity_multiplier=0.25,
            seed_offset=100,
        ),
    )

    results = ExecutionStressMatrix().run(
        dataset_id="stress-test",
        rows=[
            row("2026-01-01T00:00:00Z", 1.0),
            row("2026-01-01T00:01:00Z", 1.25),
        ],
        base_config=AdvancedBacktestConfig(),
        scenarios=scenarios,
    )

    assert [item.scenario.name for item in results] == [
        "baseline",
        "low-liquidity",
    ]


def test_same_matrix_is_deterministic():
    matrix = ExecutionStressMatrix()

    kwargs = dict(
        dataset_id="stress-test",
        rows=[
            row("2026-01-01T00:00:00Z", 1.0),
            row("2026-01-01T00:01:00Z", 1.25),
        ],
        base_config=AdvancedBacktestConfig(),
        scenarios=(
            ExecutionStressScenario("baseline"),
        ),
    )

    assert matrix.run(**kwargs) == matrix.run(**kwargs)


def test_execution_model_is_recorded():
    result = ExecutionStressMatrix().run(
        dataset_id="stress-test",
        rows=[
            row("2026-01-01T00:00:00Z", 1.0),
            row("2026-01-01T00:01:00Z", 1.25),
        ],
        base_config=AdvancedBacktestConfig(),
        scenarios=(ExecutionStressScenario("baseline"),),
    )[0]

    assert result.execution_model