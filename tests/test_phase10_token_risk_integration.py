import json

import pytest

from python.advanced_backtest_models import AdvancedBacktestConfig
from python.token_risk_batch import TokenRiskBatchRunner
from python.token_risk_status import build_token_risk_status
from python.token_risk_storage import (
    TokenRiskEvidenceStore,
    TokenRiskStorageError,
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


def batch():
    return TokenRiskBatchRunner().run(
        dataset_id="phase10-integration",
        rows=[
            row("2026-01-01T00:00:00Z"),
            row("2026-01-01T00:01:00Z"),
        ],
        base_config=AdvancedBacktestConfig(),
        seeds=(10, 20),
    )


def test_save_load_status(tmp_path):
    evidence = batch()
    store = TokenRiskEvidenceStore(tmp_path)

    path = store.save(evidence)
    before = path.read_bytes()

    loaded = store.load(evidence.batch_id)

    assert loaded["batch"]["batch_id"] == evidence.batch_id

    status = build_token_risk_status(tmp_path)

    assert status["status"] == "HEALTHY"
    assert status["verified_count"] == 1
    assert path.read_bytes() == before


def test_tampering_fails_closed(tmp_path):
    evidence = batch()
    store = TokenRiskEvidenceStore(tmp_path)

    path = store.save(evidence)

    document = json.loads(path.read_text(encoding="utf-8"))
    document["batch"]["dataset_id"] = "tampered"

    path.write_text(
        json.dumps(document),
        encoding="utf-8",
    )

    with pytest.raises(TokenRiskStorageError):
        store.load(evidence.batch_id)
