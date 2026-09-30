import json

import pytest

from python.advanced_backtest_models import AdvancedBacktestConfig
from python.regime_batch import RegimeBatchRunner
from python.regime_status import build_regime_status
from python.regime_storage import (
    RegimeEvidenceStore,
    RegimeStorageError,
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


def batch():
    return RegimeBatchRunner().run(
        dataset_id="phase9-integration",
        rows=[
            row("2026-01-01T00:00:00Z", 1),
            row("2026-01-01T00:01:00Z", 1.25),
        ],
        base_config=AdvancedBacktestConfig(),
        seeds=(10, 20),
    )


def test_save_load_and_status(tmp_path):
    evidence = batch()
    store = RegimeEvidenceStore(tmp_path)

    path = store.save(evidence)
    before = path.read_bytes()

    loaded = store.load(evidence.batch_id)

    assert loaded["batch"]["batch_id"] == evidence.batch_id

    status = build_regime_status(tmp_path)

    assert status["status"] == "HEALTHY"
    assert status["verified_count"] == 1
    assert path.read_bytes() == before


def test_tampering_fails_closed(tmp_path):
    evidence = batch()
    store = RegimeEvidenceStore(tmp_path)

    path = store.save(evidence)

    document = json.loads(
        path.read_text(encoding="utf-8")
    )

    document["batch"]["dataset_id"] = "tampered"

    path.write_text(
        json.dumps(document),
        encoding="utf-8",
    )

    with pytest.raises(RegimeStorageError):
        store.load(evidence.batch_id)
