from python.advanced_backtest_models import AdvancedBacktestConfig
from python.token_risk_batch import TokenRiskBatchRunner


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


def kwargs():
    return dict(
        dataset_id="risk-batch",
        rows=[
            row("2026-01-01T00:00:00Z"),
            row("2026-01-01T00:01:00Z"),
        ],
        base_config=AdvancedBacktestConfig(),
        seeds=(10, 20),
    )


def test_batch_is_deterministic():
    runner = TokenRiskBatchRunner()

    assert runner.run(**kwargs()) == runner.run(**kwargs())


def test_seed_change_changes_fingerprint():
    runner = TokenRiskBatchRunner()

    first = runner.run(**kwargs())

    changed = kwargs()
    changed["seeds"] = (10, 21)

    second = runner.run(**changed)

    assert first.fingerprint != second.fingerprint
