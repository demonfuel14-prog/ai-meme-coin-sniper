from python.advanced_backtest_batch import BacktestBatchRunner
from python.advanced_backtest_models import AdvancedBacktestConfig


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


def kwargs():
    return dict(
        dataset_id="batch-test",
        rows=[
            row("2026-01-01T00:00:00Z", 1.0),
            row("2026-01-01T00:01:00Z", 1.25),
        ],
        base_config=AdvancedBacktestConfig(),
        seeds=(10, 20, 30),
    )


def test_same_batch_has_same_fingerprint():
    runner = BacktestBatchRunner()
    first = runner.run(**kwargs())
    second = runner.run(**kwargs())

    assert first.batch_id == second.batch_id
    assert first.batch_fingerprint == second.batch_fingerprint
    assert first == second


def test_seed_order_is_preserved():
    result = BacktestBatchRunner().run(**kwargs())
    assert result.seeds == (10, 20, 30)
    assert tuple(item.seed for item in result.results) == (10, 20, 30)


def test_different_seed_ensemble_changes_fingerprint():
    runner = BacktestBatchRunner()

    first = runner.run(**kwargs())

    changed = kwargs()
    changed["seeds"] = (10, 20, 31)

    second = runner.run(**changed)

    assert first.batch_fingerprint != second.batch_fingerprint