import pytest

from python.historical_data_identity import (
    HistoricalDatasetIdentityBuilder,
    HistoricalDatasetIdentityError,
)
from python.historical_data_quality import HistoricalDataQualityResult
from python.historical_observation_schema import (
    CANONICAL_HISTORICAL_OBSERVATION_FIELDS,
    HISTORICAL_OBSERVATION_SCHEMA_VERSION,
)


def observation(timestamp="2026-01-01T00:00:00Z", price=1.0):
    item = {x: None for x in CANONICAL_HISTORICAL_OBSERVATION_FIELDS}
    item.update(
        schema_version=HISTORICAL_OBSERVATION_SCHEMA_VERSION,
        timestamp=timestamp,
        chain_id="solana",
        address="token",
        pair_address="pair",
        price=price,
        source_provider="geckoterminal",
        collected_at="2026-01-02T00:00:00Z",
    )
    return item


def quality(*items):
    return HistoricalDataQualityResult(
        observations=tuple(items),
        quality_profile="historical_core_v1",
        feature_available_counts={"price": len(items)},
        observation_count=len(items),
    )


def test_identity_is_deterministic():
    builder = HistoricalDatasetIdentityBuilder()
    q = quality(observation())
    assert builder.build(q) == builder.build(q)


def test_sha256_is_full_length():
    identity = HistoricalDatasetIdentityBuilder().build(
        quality(observation())
    )
    assert len(identity.content_sha256) == 64
    int(identity.content_sha256, 16)


def test_dataset_id_is_derived_from_fingerprint():
    identity = HistoricalDatasetIdentityBuilder().build(
        quality(observation())
    )
    assert identity.dataset_id == (
        "hds_" + identity.content_sha256[:24]
    )


def test_token_identity_is_explicit():
    identity = HistoricalDatasetIdentityBuilder().build(
        quality(observation())
    )
    assert identity.token.token_key == "solana:token"
    assert identity.token.pair_key == "solana:pair"


def test_price_change_changes_fingerprint():
    builder = HistoricalDatasetIdentityBuilder()
    a = builder.build(quality(observation(price=1.0)))
    b = builder.build(quality(observation(price=1.01)))
    assert a.content_sha256 != b.content_sha256
    assert a.dataset_id != b.dataset_id


def test_observation_sequence_changes_fingerprint():
    builder = HistoricalDatasetIdentityBuilder()
    a = builder.build(
        quality(
            observation("2026-01-01T00:00:00Z"),
            observation("2026-01-01T00:01:00Z"),
        )
    )
    b = builder.build(
        quality(
            observation("2026-01-01T00:01:00Z"),
            observation("2026-01-01T00:00:00Z"),
        )
    )
    assert a.content_sha256 != b.content_sha256


def test_first_and_last_timestamp_recorded():
    identity = HistoricalDatasetIdentityBuilder().build(
        quality(
            observation("2026-01-01T00:00:00Z"),
            observation("2026-01-01T00:01:00Z"),
        )
    )
    assert identity.first_timestamp == "2026-01-01T00:00:00Z"
    assert identity.last_timestamp == "2026-01-01T00:01:00Z"


def test_mixed_token_dataset_fails_closed():
    second = observation("2026-01-01T00:01:00Z")
    second["address"] = "different-token"
    with pytest.raises(HistoricalDatasetIdentityError):
        HistoricalDatasetIdentityBuilder().build(
            quality(observation(), second)
        )


def test_empty_dataset_fails_closed():
    with pytest.raises(HistoricalDatasetIdentityError):
        HistoricalDatasetIdentityBuilder().build(quality())