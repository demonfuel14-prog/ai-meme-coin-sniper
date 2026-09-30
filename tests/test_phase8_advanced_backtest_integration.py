import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from python.advanced_backtest_batch import BacktestBatchRunner
from python.advanced_backtest_models import AdvancedBacktestConfig
from python.advanced_backtest_status import build_advanced_backtest_status
from python.advanced_backtest_storage import (
    AdvancedBacktestResultStore,
    AdvancedBacktestStorageError,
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


def build_batch():
    return BacktestBatchRunner().run(
        dataset_id="phase8-integration",
        rows=[
            row("2026-01-01T00:00:00Z", 1.0),
            row("2026-01-01T00:01:00Z", 1.25),
            row("2026-01-01T00:02:00Z", 1.0),
        ],
        base_config=AdvancedBacktestConfig(),
        seeds=(10, 20, 30),
    )


def test_save_load_and_status_are_verified(tmp_path):
    batch = build_batch()
    store = AdvancedBacktestResultStore(tmp_path)

    path = store.save(batch)
    before = path.read_bytes()

    loaded = store.load(batch.batch_id)

    assert loaded["batch"]["batch_id"] == batch.batch_id

    status = build_advanced_backtest_status(tmp_path)

    assert status["status"] == "HEALTHY"
    assert status["verified_count"] == 1
    assert status["invalid_count"] == 0
    assert path.read_bytes() == before


def test_tampering_fails_closed(tmp_path):
    batch = build_batch()
    store = AdvancedBacktestResultStore(tmp_path)

    path = store.save(batch)

    document = json.loads(
        path.read_text(encoding="utf-8")
    )

    document["batch"]["dataset_id"] = "tampered"

    path.write_text(
        json.dumps(document),
        encoding="utf-8",
    )

    with pytest.raises(AdvancedBacktestStorageError):
        store.load(batch.batch_id)


def test_cross_process_read_is_stable(tmp_path):
    batch = build_batch()
    store = AdvancedBacktestResultStore(tmp_path)
    store.save(batch)

    repo_root = Path(__file__).resolve().parents[1]

    code = r"""
import json
from pathlib import Path
import sys

from python.advanced_backtest_status import (
    build_advanced_backtest_status,
)
from python.advanced_backtest_storage import (
    AdvancedBacktestResultStore,
)

root = Path(sys.argv[1])
batch_id = sys.argv[2]

document = AdvancedBacktestResultStore(root).load(batch_id)
status = build_advanced_backtest_status(root)

print(
    json.dumps(
        {
            "batch_id": document["batch"]["batch_id"],
            "fingerprint": document["batch"]["batch_fingerprint"],
            "status": status["status"],
            "verified_count": status["verified_count"],
        },
        sort_keys=True,
    )
)
"""

    env = dict(os.environ)
    env["PYTHONPATH"] = (
        str(repo_root)
        + os.pathsep
        + env.get("PYTHONPATH", "")
    )

    completed = subprocess.run(
        [
            sys.executable,
            "-c",
            code,
            str(tmp_path),
            batch.batch_id,
        ],
        cwd=repo_root,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr

    result = json.loads(completed.stdout)

    assert result["batch_id"] == batch.batch_id
    assert result["fingerprint"] == batch.batch_fingerprint
    assert result["status"] == "HEALTHY"
    assert result["verified_count"] == 1