from python.advanced_backtest_models import AdvancedBacktestConfig
from python.backtest_execution_stress import ExecutionStressScenario
from python.regime_execution_stress import RegimeExecutionStressRunner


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


def test_stress_scenarios_are_deterministic():
    kwargs = dict(
        dataset_id="regime-stress",
        rows=[
            row("2026-01-01T00:00:00Z", 1.0),
            row("2026-01-01T00:01:00Z", 1.25),
        ],
        base_config=AdvancedBacktestConfig(),
        scenarios=(
            ExecutionStressScenario("baseline"),
            ExecutionStressScenario(
                "thin",
                liquidity_multiplier=0.25,
                seed_offset=100,
            ),
        ),
    )

    runner = RegimeExecutionStressRunner()

    assert runner.run(**kwargs) == runner.run(**kwargs)


def test_original_regime_identity_is_preserved_under_execution_stress():
    result = RegimeExecutionStressRunner().run(
        dataset_id="regime-stress",
        rows=[
            row("2026-01-01T00:00:00Z", 1.0),
            row("2026-01-01T00:01:00Z", 1.25),
        ],
        base_config=AdvancedBacktestConfig(),
        scenarios=(
            ExecutionStressScenario(
                "thin",
                liquidity_multiplier=0.1,
            ),
        ),
    )[0]

    assert len(result.evidence.regimes) == 2
