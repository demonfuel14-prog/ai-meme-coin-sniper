import json

from python.historical_data_identity import (
    HistoricalDatasetIdentityBuilder,
)
from python.historical_data_quality import (
    HistoricalDataQualityResult,
)
from python.historical_data_status import (
    HISTORICAL_DATA_STATUS_VERSION,
    build_historical_data_status,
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
        source_provider="test-provider",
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

    feature_counts = {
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
        feature_available_counts=feature_counts,
        observation_count=1,
    )


def save_dataset(
    root,
    value,
):
    identity = (
        HistoricalDatasetIdentityBuilder()
        .build(value)
    )

    store = HistoricalDatasetStore(
        root
    )

    stored = store.save(
        value,
        identity,
    )

    return (
        identity,
        stored,
    )


def test_status_version():
    assert (
        HISTORICAL_DATA_STATUS_VERSION
        == "historical_data_status_v1"
    )


def test_missing_root_is_read_only_and_reports_no_datasets(
    tmp_path,
):
    root = (
        tmp_path
        / "does-not-exist"
    )

    result = build_historical_data_status(
        root
    )

    assert result["read_only"] is True
    assert result["status"] == "NO_DATASETS"
    assert result["dataset_count"] == 0
    assert result["verified_count"] == 0
    assert result["invalid_count"] == 0

    # Status inspection must not create storage.
    assert not root.exists()


def test_verified_dataset_summary(
    tmp_path,
):
    identity, stored = save_dataset(
        tmp_path,
        quality(
            complete=True
        ),
    )

    before = stored.path.read_bytes()

    result = build_historical_data_status(
        tmp_path
    )

    after = stored.path.read_bytes()

    assert before == after

    assert result["status"] == "HEALTHY"
    assert result["dataset_count"] == 1
    assert result["verified_count"] == 1
    assert result["invalid_count"] == 0
    assert result["total_observations"] == 1

    assert (
        result[
            "legacy_backtest_ready_count"
        ]
        == 1
    )

    dataset = result["datasets"][0]

    assert (
        dataset["dataset_id"]
        == identity.dataset_id
    )

    assert (
        dataset["verification_status"]
        == "VERIFIED"
    )

    assert (
        dataset["legacy_backtest_ready"]
        is True
    )

    assert (
        dataset["missing_backtest_features"]
        == []
    )

    assert dataset["chain_id"] == "solana"
    assert dataset["token_address"] == "token"
    assert dataset["pair_address"] == "pair"

    assert dataset["source_providers"] == [
        "test-provider"
    ]


def test_sparse_dataset_reports_missing_backtest_features(
    tmp_path,
):
    identity, _ = save_dataset(
        tmp_path,
        quality(
            complete=False
        ),
    )

    result = build_historical_data_status(
        tmp_path
    )

    assert result["verified_count"] == 1

    assert (
        result[
            "legacy_backtest_ready_count"
        ]
        == 0
    )

    dataset = result["datasets"][0]

    assert (
        dataset["dataset_id"]
        == identity.dataset_id
    )

    assert (
        dataset["legacy_backtest_ready"]
        is False
    )

    assert set(
        dataset[
            "missing_backtest_features"
        ]
    ) == {
        "liquidity_usd",
        "volume_24h_usd",
        "buys_24h",
        "sells_24h",
    }


def test_invalid_dataset_degrades_status_without_mutation(
    tmp_path,
):
    broken = (
        tmp_path
        / "hds_broken.json"
    )

    original = b'{"broken":true}\n'

    broken.write_bytes(
        original
    )

    result = build_historical_data_status(
        tmp_path
    )

    assert result["status"] == "DEGRADED"
    assert result["dataset_count"] == 1
    assert result["verified_count"] == 0
    assert result["invalid_count"] == 1

    assert (
        result["datasets"][0][
            "verification_status"
        ]
        == "INVALID"
    )

    assert (
        broken.read_bytes()
        == original
    )


def test_status_is_deterministic(
    tmp_path,
):
    save_dataset(
        tmp_path,
        quality(
            complete=True
        ),
    )

    first = build_historical_data_status(
        tmp_path
    )

    second = build_historical_data_status(
        tmp_path
    )

    assert first == second


def test_feature_counts_are_aggregated(
    tmp_path,
):
    save_dataset(
        tmp_path,
        quality(
            complete=True
        ),
    )

    result = build_historical_data_status(
        tmp_path
    )

    counts = result[
        "feature_available_counts"
    ]

    assert counts["price"] == 1
    assert counts["liquidity_usd"] == 1
    assert counts["volume_24h_usd"] == 1
    assert counts["buys_24h"] == 1
    assert counts["sells_24h"] == 1