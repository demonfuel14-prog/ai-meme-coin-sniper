from python.advanced_backtest_models import AdvancedBacktestConfig
from python.backtest_parameter_variation import (
    BacktestParameterSet,
    BacktestParameterVariationRunner,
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


def test_parameter_sets_remain_in_input_order():
    sets = (
        BacktestParameterSet(65, 7.5, 20.0),
        BacktestParameterSet(70, 10.0, 25.0),
        BacktestParameterSet(60, 5.0, 15.0),
    )

    results = BacktestParameterVariationRunner().run(
        dataset_id="variation-test",
        rows=[
            row("2026-01-01T00:00:00Z", 1.0),
            row("2026-01-01T00:01:00Z", 1.25),
        ],
        base_config=AdvancedBacktestConfig(),
        parameter_sets=sets,
    )

    assert tuple(item.parameters for item in results) == sets


def test_runner_does_not_expose_selection_api():
    runner = BacktestParameterVariationRunner()

    for forbidden in (
        "select_best",
        "winner",
        "promote",
        "recommend",
    ):
        assert not hasattr(runner, forbidden)


def test_same_inputs_are_deterministic():
    runner = BacktestParameterVariationRunner()

    kwargs = dict(
        dataset_id="variation-test",
        rows=[
            row("2026-01-01T00:00:00Z", 1.0),
            row("2026-01-01T00:01:00Z", 1.25),
        ],
        base_config=AdvancedBacktestConfig(),
        parameter_sets=(
            BacktestParameterSet(65, 7.5, 20.0),
        ),
    )

    assert runner.run(**kwargs) == runner.run(**kwargs)