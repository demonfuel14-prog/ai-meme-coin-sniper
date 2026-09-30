import json

import pytest

from python.historical_data_identity import HistoricalDatasetIdentityBuilder
from python.historical_data_quality import HistoricalDataQualityResult
from python.historical_dataset_storage import (
    HISTORICAL_DATASET_STORAGE_VERSION,
    HistoricalDatasetStorageError,
    HistoricalDatasetStore,
)
from python.historical_observation_schema import (
    CANONICAL_HISTORICAL_OBSERVATION_FIELDS,
    HISTORICAL_OBSERVATION_SCHEMA_VERSION,
)


def observation(price=1.0):
    item = {x: None for x in CANONICAL_HISTORICAL_OBSERVATION_FIELDS}
    item.update(
        schema_version=HISTORICAL_OBSERVATION_SCHEMA_VERSION,
        timestamp="2026-01-01T00:00:00Z",
        chain_id="solana",
        address="token",
        pair_address="pair",
        price=price,
        source_provider="geckoterminal",
        collected_at="2026-01-02T00:00:00Z",
    )
    return item


def quality(price=1.0):
    item = observation(price)
    return HistoricalDataQualityResult(
        observations=(item,),
        quality_profile="historical_core_v1",
        feature_available_counts={"price": 1},
        observation_count=1,
    )


def test_storage_version():
    assert HISTORICAL_DATASET_STORAGE_VERSION == (
        "historical_dataset_storage_v1"
    )


def test_save_creates_dataset_file(tmp_path):
    q = quality()
    identity = HistoricalDatasetIdentityBuilder().build(q)
    stored = HistoricalDatasetStore(tmp_path).save(q, identity)
    assert stored.path.is_file()
    assert stored.dataset_id == identity.dataset_id


def test_saved_document_round_trips(tmp_path):
    q = quality()
    identity = HistoricalDatasetIdentityBuilder().build(q)
    store = HistoricalDatasetStore(tmp_path)
    store.save(q, identity)
    loaded = store.load(identity.dataset_id)
    assert loaded.document["identity"]["content_sha256"] == (
        identity.content_sha256
    )
    assert loaded.document["observations"] == list(q.observations)


def test_same_dataset_save_is_idempotent(tmp_path):
    q = quality()
    identity = HistoricalDatasetIdentityBuilder().build(q)
    store = HistoricalDatasetStore(tmp_path)
    first = store.save(q, identity).path.read_bytes()
    second = store.save(q, identity).path.read_bytes()
    assert first == second


def test_mismatched_identity_fails_closed(tmp_path):
    q1 = quality(1.0)
    q2 = quality(2.0)
    wrong = HistoricalDatasetIdentityBuilder().build(q2)
    with pytest.raises(HistoricalDatasetStorageError):
        HistoricalDatasetStore(tmp_path).save(q1, wrong)


def test_existing_different_bytes_are_never_silently_overwritten(tmp_path):
    q = quality()
    identity = HistoricalDatasetIdentityBuilder().build(q)
    store = HistoricalDatasetStore(tmp_path)
    stored = store.save(q, identity)
    stored.path.write_text('{"tampered":true}\n', encoding="utf-8")

    with pytest.raises(HistoricalDatasetStorageError, match="overwrite"):
        store.save(q, identity)

    assert json.loads(stored.path.read_text()) == {"tampered": True}


def test_missing_dataset_fails_closed(tmp_path):
    with pytest.raises(HistoricalDatasetStorageError):
        HistoricalDatasetStore(tmp_path).load("hds_1234567890abcdef")


def test_invalid_dataset_id_fails_closed(tmp_path):
    with pytest.raises(HistoricalDatasetStorageError):
        HistoricalDatasetStore(tmp_path).load("../../escape")


def test_storage_does_not_create_repo_data_during_tests(tmp_path):
    q = quality()
    identity = HistoricalDatasetIdentityBuilder().build(q)
    stored = HistoricalDatasetStore(tmp_path).save(q, identity)
    assert stored.path.parent == tmp_path