"""Phase 7 Step 19 full historical-pipeline integration tests."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

from python.historical_backtest_bridge import (
    HistoricalBacktestBridge,
)
from python.historical_data_identity import (
    HistoricalDatasetIdentityBuilder,
)
from python.historical_data_integrity import (
    HistoricalObservationIntegrity,
)
from python.historical_data_normalizer import (
    HISTORICAL_DATA_NORMALIZER_VERSION,
    HistoricalNormalizationResult,
)
from python.historical_data_quality import (
    HistoricalDataQualityValidator,
    LEGACY_BACKTEST_PROFILE,
)
from python.historical_data_status import (
    build_historical_data_status,
)
from python.historical_dataset_storage import (
    HistoricalDatasetStore,
)
from python.historical_dataset_verifier import (
    HistoricalDatasetVerifier,
)
from python.historical_observation_schema import (
    BACKTEST_COMPATIBILITY_FIELDS,
    CANONICAL_HISTORICAL_OBSERVATION_FIELDS,
    HISTORICAL_OBSERVATION_SCHEMA_VERSION,
)


def observation(
    *,
    timestamp: str,
    price: float,
    source_reference: str,
):
    value = {
        field: None
        for field
        in CANONICAL_HISTORICAL_OBSERVATION_FIELDS
    }

    value.update(
        schema_version=(
            HISTORICAL_OBSERVATION_SCHEMA_VERSION
        ),
        timestamp=timestamp,
        chain_id="solana",
        address="token-phase7",
        name="Phase Seven Token",
        symbol="P7",
        pair_address="pair-phase7",
        price=price,
        liquidity_usd=50000.0,
        volume_24h_usd=25000.0,
        buys_24h=100,
        sells_24h=50,
        source_provider="integration-provider",
        source_reference=source_reference,
        collected_at="2026-09-29T12:00:00Z",
    )

    return value


def normalized_fixture():
    newer = observation(
        timestamp="2026-09-29T11:00:00Z",
        price=1.25,
        source_reference="page-2",
    )

    older = observation(
        timestamp="2026-09-29T10:00:00Z",
        price=1.00,
        source_reference="page-1",
    )

    duplicate_older = dict(
        older
    )

    return HistoricalNormalizationResult(
        normalizer_version=(
            HISTORICAL_DATA_NORMALIZER_VERSION
        ),
        source_provider="integration-provider",
        source_adapter_version="integration-adapter-v1",
        observations=(
            newer,
            older,
            duplicate_older,
        ),
        input_page_count=2,
        input_record_count=3,
    )


def build_pipeline(root: Path):
    normalized = normalized_fixture()

    integrity = (
        HistoricalObservationIntegrity()
        .process(normalized)
    )

    assert integrity.input_observation_count == 3
    assert integrity.duplicate_count == 1
    assert integrity.observation_count == 2

    assert [
        item["timestamp"]
        for item
        in integrity.observations
    ] == [
        "2026-09-29T10:00:00Z",
        "2026-09-29T11:00:00Z",
    ]

    quality = (
        HistoricalDataQualityValidator()
        .validate(
            integrity,
            profile=LEGACY_BACKTEST_PROFILE,
        )
    )

    assert quality.observation_count == 2

    identity = (
        HistoricalDatasetIdentityBuilder()
        .build(quality)
    )

    store = HistoricalDatasetStore(
        root
    )

    stored = store.save(
        quality,
        identity,
    )

    verification = (
        HistoricalDatasetVerifier()
        .verify(stored)
    )

    return {
        "normalized": normalized,
        "integrity": integrity,
        "quality": quality,
        "identity": identity,
        "store": store,
        "stored": stored,
        "verification": verification,
    }


def test_full_verified_dataset_to_consumer_pipeline(
    tmp_path,
):
    result = build_pipeline(
        tmp_path
    )

    identity = result["identity"]
    store = result["store"]
    stored = result["stored"]

    source_before = stored.path.read_bytes()

    rows = HistoricalBacktestBridge(
        store
    ).load_rows(
        identity.dataset_id
    )

    assert len(rows) == 2

    assert tuple(
        rows[0].keys()
    ) == BACKTEST_COMPATIBILITY_FIELDS

    assert [
        row["timestamp"]
        for row in rows
    ] == [
        "2026-09-29T10:00:00Z",
        "2026-09-29T11:00:00Z",
    ]

    assert [
        row["price"]
        for row in rows
    ] == [
        1.00,
        1.25,
    ]

    status = build_historical_data_status(
        tmp_path
    )

    assert status["read_only"] is True
    assert status["status"] == "HEALTHY"
    assert status["dataset_count"] == 1
    assert status["verified_count"] == 1
    assert status["invalid_count"] == 0
    assert status["total_observations"] == 2

    assert (
        status[
            "legacy_backtest_ready_count"
        ]
        == 1
    )

    assert (
        status["datasets"][0][
            "dataset_id"
        ]
        == identity.dataset_id
    )

    assert (
        status["datasets"][0][
            "legacy_backtest_ready"
        ]
        is True
    )

    # Every consumer operation must leave the immutable
    # historical dataset byte-exact.
    assert (
        stored.path.read_bytes()
        == source_before
    )


def test_pipeline_identity_is_deterministic(
    tmp_path,
):
    first_root = (
        tmp_path
        / "first"
    )

    second_root = (
        tmp_path
        / "second"
    )

    first = build_pipeline(
        first_root
    )

    second = build_pipeline(
        second_root
    )

    assert (
        first["identity"]
        == second["identity"]
    )

    assert (
        first["identity"].dataset_id
        == second["identity"].dataset_id
    )

    assert (
        first["identity"].content_sha256
        == second["identity"].content_sha256
    )

    assert (
        first["stored"].path.read_bytes()
        == second["stored"].path.read_bytes()
    )

    first_rows = HistoricalBacktestBridge(
        first["store"]
    ).load_rows(
        first["identity"].dataset_id
    )

    second_rows = HistoricalBacktestBridge(
        second["store"]
    ).load_rows(
        second["identity"].dataset_id
    )

    assert first_rows == second_rows


def test_cross_process_identity_verification_and_consumer_read(
    tmp_path,
):
    result = build_pipeline(
        tmp_path
    )

    identity = result["identity"]
    stored = result["stored"]

    source_before = stored.path.read_bytes()

    repo_root = (
        Path(__file__)
        .resolve()
        .parents[1]
    )

    child_code = r'''
import json
from pathlib import Path
import sys

from python.historical_backtest_bridge import (
    HistoricalBacktestBridge,
)
from python.historical_data_status import (
    build_historical_data_status,
)
from python.historical_dataset_storage import (
    HistoricalDatasetStore,
)
from python.historical_dataset_verifier import (
    HistoricalDatasetVerifier,
)


root = Path(sys.argv[1])
dataset_id = sys.argv[2]

store = HistoricalDatasetStore(root)

stored = store.load(dataset_id)

verification = (
    HistoricalDatasetVerifier()
    .verify(stored)
)

if verification.verified is not True:
    raise SystemExit(
        "dataset verification failed across process"
    )

if verification.dataset_id != dataset_id:
    raise SystemExit(
        "dataset identity changed across process"
    )

rows = HistoricalBacktestBridge(
    store
).load_rows(
    dataset_id
)

status = build_historical_data_status(
    root
)

print(
    json.dumps(
        {
            "dataset_id": (
                verification.dataset_id
            ),
            "content_sha256": (
                verification.content_sha256
            ),
            "row_count": len(rows),
            "first_timestamp": (
                rows[0]["timestamp"]
            ),
            "last_timestamp": (
                rows[-1]["timestamp"]
            ),
            "status": status["status"],
            "verified_count": (
                status["verified_count"]
            ),
            "legacy_ready_count": (
                status[
                    "legacy_backtest_ready_count"
                ]
            ),
        },
        sort_keys=True,
    )
)
'''

    env = dict(
        os.environ
    )

    existing_pythonpath = env.get(
        "PYTHONPATH",
        "",
    )

    env["PYTHONPATH"] = (
        str(repo_root)
        if not existing_pythonpath
        else (
            str(repo_root)
            + os.pathsep
            + existing_pythonpath
        )
    )

    completed = subprocess.run(
        [
            sys.executable,
            "-c",
            child_code,
            str(tmp_path),
            identity.dataset_id,
        ],
        cwd=repo_root,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0, (
        completed.stdout
        + "\n"
        + completed.stderr
    )

    output_lines = [
        line
        for line
        in completed.stdout.splitlines()
        if line.strip()
    ]

    assert output_lines

    child_result = json.loads(
        output_lines[-1]
    )

    assert (
        child_result["dataset_id"]
        == identity.dataset_id
    )

    assert (
        child_result["content_sha256"]
        == identity.content_sha256
    )

    assert child_result["row_count"] == 2

    assert (
        child_result["first_timestamp"]
        == "2026-09-29T10:00:00Z"
    )

    assert (
        child_result["last_timestamp"]
        == "2026-09-29T11:00:00Z"
    )

    assert child_result["status"] == "HEALTHY"
    assert child_result["verified_count"] == 1
    assert child_result["legacy_ready_count"] == 1

    # Fresh-process verification/consumer access is read-only.
    assert (
        stored.path.read_bytes()
        == source_before
    )


def test_bridge_export_is_cross_consumer_deterministic(
    tmp_path,
):
    dataset_root = (
        tmp_path
        / "datasets"
    )

    result = build_pipeline(
        dataset_root
    )

    bridge = HistoricalBacktestBridge(
        result["store"]
    )

    first = (
        tmp_path
        / "first-export.json"
    )

    second = (
        tmp_path
        / "second-export.json"
    )

    bridge.export_json(
        result["identity"].dataset_id,
        first,
    )

    bridge.export_json(
        result["identity"].dataset_id,
        second,
    )

    assert (
        first.read_bytes()
        == second.read_bytes()
    )

    payload = json.loads(
        first.read_text(
            encoding="utf-8"
        )
    )

    assert len(payload) == 2

    assert [
        item["timestamp"]
        for item in payload
    ] == [
        "2026-09-29T10:00:00Z",
        "2026-09-29T11:00:00Z",
    ]


def test_integration_has_zero_execution_authority():
    from python import historical_backtest_bridge
    from python import historical_data_status

    bridge_source = Path(
        historical_backtest_bridge.__file__
    ).read_text(
        encoding="utf-8"
    ).lower()

    status_source = Path(
        historical_data_status.__file__
    ).read_text(
        encoding="utf-8"
    ).lower()

    combined = (
        bridge_source
        + "\n"
        + status_source
    )

    forbidden = (
        "send_transaction(",
        "place_order(",
        "execute_trade(",
        "wallet.connect(",
        "promote_champion(",
        "execute_atomic_champion_promotion(",
    )

    for token in forbidden:
        assert token not in combined