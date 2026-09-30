from python.advanced_backtest_models import AdvancedBacktestConfig
from python.backtest_parameter_variation import BacktestParameterSet
from python.backtest_train_validation import (
    ProtectedTrainValidationRunner,
    protected_chronological_split,
)


def row(timestamp):
    return {
        "timestamp": timestamp,
        "address": "token",
        "name": "Token",
        "symbol": "TOK",
        "price": 1.0,
        "liquidity_usd": 50000.0,
        "volume_24h_usd": 60000.0,
        "buys_24h": 200,
        "sells_24h": 50,
    }


def rows():
    return [
        row("2026-01-01T00:00:00Z"),
        row("2026-01-01T00:01:00Z"),
        row("2026-01-01T00:02:00Z"),
        row("2026-01-01T00:03:00Z"),
        row("2026-01-01T00:04:00Z"),
        row("2026-01-01T00:05:00Z"),
    ]


def test_split_is_strictly_chronological():
    split = protected_chronological_split(
        rows(),
        train_fraction=0.5,
    )

    assert (
        split.train_last_timestamp
        < split.validation_first_timestamp
    )


def test_no_observation_overlap():
    split = protected_chronological_split(
        rows(),
        train_fraction=0.5,
    )

    train = {
        (item["address"], item["timestamp"])
        for item in split.train_rows
    }

    validation = {
        (item["address"], item["timestamp"])
        for item in split.validation_rows
    }

    assert train.isdisjoint(validation)


def test_same_parameters_are_run_on_both_partitions():
    parameters = (
        BacktestParameterSet(65, 7.5, 20.0),
    )

    result = ProtectedTrainValidationRunner().run(
        dataset_id="protected-test",
        rows=rows(),
        base_config=AdvancedBacktestConfig(),
        parameter_sets=parameters,
        train_fraction=0.5,
    )

    assert result[0].train.parameters == parameters[0]
    assert result[0].validation.parameters == parameters[0]


def test_runner_exposes_no_selection_api():
    runner = ProtectedTrainValidationRunner()
    assert not hasattr(runner, "select_best")
    assert not hasattr(runner, "promote")