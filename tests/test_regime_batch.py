from python.advanced_backtest_models import AdvancedBacktestConfig
from python.regime_batch import RegimeBatchRunner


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


def kwargs():
    return dict(
        dataset_id="regime-batch",
        rows=[
            row("2026-01-01T00:00:00Z", 1),
            row("2026-01-01T00:01:00Z", 1.25),
        ],
        base_config=AdvancedBacktestConfig(),
        seeds=(10, 20),
    )


def test_batch_fingerprint_is_deterministic():
    runner = RegimeBatchRunner()

    first = runner.run(**kwargs())
    second = runner.run(**kwargs())

    assert first == second
    assert first.fingerprint == second.fingerprint


def test_seed_change_changes_fingerprint():
    runner = RegimeBatchRunner()

    first = runner.run(**kwargs())

    changed = kwargs()
    changed["seeds"] = (10, 21)

    second = runner.run(**changed)

    assert first.fingerprint != second.fingerprint
