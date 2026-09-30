import json

import pytest

from python.historical_backtest_bridge import (
    HISTORICAL_BACKTEST_BRIDGE_VERSION,
    HistoricalBacktestBridge,
    HistoricalBacktestBridgeError,
)
from python.historical_data_identity import (
    HistoricalDatasetIdentityBuilder,
)
from python.historical_data_quality import (
    HistoricalDataQualityResult,
    LEGACY_BACKTEST_PROFILE,
)
from python.historical_dataset_storage import (
    HistoricalDatasetStore,
)
from python.historical_observation_schema import (
    BACKTEST_COMPATIBILITY_FIELDS,
    CANONICAL_HISTORICAL_OBSERVATION_FIELDS,
    HISTORICAL_OBSERVATION_SCHEMA_VERSION,
)


def quality(
    *,
    complete=True,
):
    observation = {
        field: None
        for field
        in CANONICAL_HISTORICAL_OBSERVATION_FIELDS
    }

    observation.update(
        schema_version=(
            HISTORICAL_OBSERVATION_SCHEMA_VERSION
        ),
        timestamp="2026-01-01T00:00:00Z",
        chain_id="solana",
        address="token",
        pair_address="pair",
        name="Token",
        symbol="TOK",
        price=1.25,
        source_provider="test",
        source_reference="test-source",
        collected_at="2026-01-02T00:00:00Z",
    )

    if complete:
        observation.update(
            liquidity_usd=50000.0,
            volume_24h_usd=25000.0,
            buys_24h=100,
            sells_24h=50,
        )

    available = {
        field: int(
            observation.get(field)
            is not None
        )
        for field
        in BACKTEST_COMPATIBILITY_FIELDS
    }

    return HistoricalDataQualityResult(
        observations=(
            observation,
        ),
        quality_profile="historical_core_v1",
        feature_available_counts=available,
        observation_count=1,
    )


def save_dataset(
    tmp_path,
    value,
):
    identity = (
        HistoricalDatasetIdentityBuilder()
        .build(value)
    )

    store = HistoricalDatasetStore(
        tmp_path
    )

    store.save(
        value,
        identity,
    )

    return (
        store,
        identity,
    )


def test_bridge_version():
    assert (
        HISTORICAL_BACKTEST_BRIDGE_VERSION
        == "historical_backtest_bridge_v1"
    )


def test_bridge_exposes_existing_contract(
    tmp_path,
):
    store = HistoricalDatasetStore(
        tmp_path
    )

    bridge = HistoricalBacktestBridge(
        store
    )

    assert (
        bridge.compatibility_fields
        == BACKTEST_COMPATIBILITY_FIELDS
    )

    assert (
        bridge.quality_profile
        == LEGACY_BACKTEST_PROFILE
    )


def test_complete_dataset_maps_to_existing_contract(
    tmp_path,
):
    store, identity = save_dataset(
        tmp_path,
        quality(
            complete=True
        ),
    )

    rows = HistoricalBacktestBridge(
        store
    ).load_rows(
        identity.dataset_id
    )

    assert len(
        rows
    ) == 1

    assert tuple(
        rows[0].keys()
    ) == BACKTEST_COMPATIBILITY_FIELDS

    assert rows[0] == {
        "timestamp": "2026-01-01T00:00:00Z",
        "address": "token",
        "name": "Token",
        "symbol": "TOK",
        "price": 1.25,
        "liquidity_usd": 50000.0,
        "volume_24h_usd": 25000.0,
        "buys_24h": 100,
        "sells_24h": 50,
    }


def test_missing_legacy_features_fail_closed(
    tmp_path,
):
    store, identity = save_dataset(
        tmp_path,
        quality(
            complete=False
        ),
    )

    with pytest.raises(
        HistoricalBacktestBridgeError,
        match="legacy-backtest compatible",
    ):
        HistoricalBacktestBridge(
            store
        ).load_rows(
            identity.dataset_id
        )


def test_load_rows_does_not_modify_source_dataset(
    tmp_path,
):
    store, identity = save_dataset(
        tmp_path,
        quality(
            complete=True
        ),
    )

    source_path = store.load(
        identity.dataset_id
    ).path

    before = source_path.read_bytes()

    HistoricalBacktestBridge(
        store
    ).load_rows(
        identity.dataset_id
    )

    after = source_path.read_bytes()

    assert before == after


def test_export_is_deterministic(
    tmp_path,
):
    dataset_root = (
        tmp_path
        / "datasets"
    )

    store, identity = save_dataset(
        dataset_root,
        quality(
            complete=True
        ),
    )

    bridge = HistoricalBacktestBridge(
        store
    )

    first = (
        tmp_path
        / "first.json"
    )

    second = (
        tmp_path
        / "second.json"
    )

    bridge.export_json(
        identity.dataset_id,
        first,
    )

    bridge.export_json(
        identity.dataset_id,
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

    assert len(
        payload
    ) == 1

    assert tuple(
        payload[0].keys()
    ) == BACKTEST_COMPATIBILITY_FIELDS


def test_export_does_not_modify_source_dataset(
    tmp_path,
):
    dataset_root = (
        tmp_path
        / "datasets"
    )

    store, identity = save_dataset(
        dataset_root,
        quality(
            complete=True
        ),
    )

    source_path = store.load(
        identity.dataset_id
    ).path

    before = source_path.read_bytes()

    HistoricalBacktestBridge(
        store
    ).export_json(
        identity.dataset_id,
        tmp_path
        / "export.json",
    )

    assert (
        source_path.read_bytes()
        == before
    )


def test_existing_export_fails_closed_by_default(
    tmp_path,
):
    dataset_root = (
        tmp_path
        / "datasets"
    )

    store, identity = save_dataset(
        dataset_root,
        quality(
            complete=True
        ),
    )

    output = (
        tmp_path
        / "export.json"
    )

    output.write_text(
        "do-not-overwrite",
        encoding="utf-8",
    )

    with pytest.raises(
        HistoricalBacktestBridgeError,
        match="output already exists",
    ):
        HistoricalBacktestBridge(
            store
        ).export_json(
            identity.dataset_id,
            output,
        )

    assert (
        output.read_text(
            encoding="utf-8"
        )
        == "do-not-overwrite"
    )


def test_explicit_export_overwrite_is_deterministic(
    tmp_path,
):
    dataset_root = (
        tmp_path
        / "datasets"
    )

    store, identity = save_dataset(
        dataset_root,
        quality(
            complete=True
        ),
    )

    output = (
        tmp_path
        / "export.json"
    )

    output.write_text(
        "old",
        encoding="utf-8",
    )

    HistoricalBacktestBridge(
        store
    ).export_json(
        identity.dataset_id,
        output,
        overwrite=True,
    )

    payload = json.loads(
        output.read_text(
            encoding="utf-8"
        )
    )

    assert payload[0][
        "address"
    ] == "token"


def test_bridge_has_no_backtest_execution_api(
    tmp_path,
):
    bridge = HistoricalBacktestBridge(
        HistoricalDatasetStore(
            tmp_path
        )
    )

    assert not hasattr(
        bridge,
        "run"
    )

    assert not hasattr(
        bridge,
        "execute"
    )

    assert not hasattr(
        bridge,
        "trade"
    )