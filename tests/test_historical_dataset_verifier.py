import copy

import pytest

from python.historical_data_identity import HistoricalDatasetIdentityBuilder
from python.historical_data_quality import HistoricalDataQualityResult
from python.historical_dataset_storage import HistoricalDatasetStore
from python.historical_dataset_verifier import (
    HistoricalDatasetIntegrityError,
    HistoricalDatasetVerifier,
)
from python.historical_observation_schema import (
    CANONICAL_HISTORICAL_OBSERVATION_FIELDS,
    HISTORICAL_OBSERVATION_SCHEMA_VERSION,
)


def quality():
    item = {x: None for x in CANONICAL_HISTORICAL_OBSERVATION_FIELDS}
    item.update(
        schema_version=HISTORICAL_OBSERVATION_SCHEMA_VERSION,
        timestamp="2026-01-01T00:00:00Z",
        chain_id="solana",
        address="token",
        pair_address="pair",
        price=1.0,
        source_provider="geckoterminal",
        collected_at="2026-01-02T00:00:00Z",
    )
    return HistoricalDataQualityResult(
        observations=(item,),
        quality_profile="historical_core_v1",
        feature_available_counts={"price": 1},
        observation_count=1,
    )


def test_valid_stored_dataset_verifies(tmp_path):
    q = quality()
    identity = HistoricalDatasetIdentityBuilder().build(q)
    stored = HistoricalDatasetStore(tmp_path).save(q, identity)
    result = HistoricalDatasetVerifier().verify(stored)
    assert result.verified is True
    assert result.content_sha256 == identity.content_sha256


def test_modified_observation_is_detected(tmp_path):
    q = quality()
    identity = HistoricalDatasetIdentityBuilder().build(q)
    stored = HistoricalDatasetStore(tmp_path).save(q, identity)
    document = copy.deepcopy(stored.document)
    document["observations"][0]["price"] = 999

    tampered = type(stored)(
        storage_version=stored.storage_version,
        dataset_id=stored.dataset_id,
        path=stored.path,
        document=document,
    )

    with pytest.raises(HistoricalDatasetIntegrityError):
        HistoricalDatasetVerifier().verify(tampered)


def test_modified_identity_is_detected(tmp_path):
    q = quality()
    identity = HistoricalDatasetIdentityBuilder().build(q)
    stored = HistoricalDatasetStore(tmp_path).save(q, identity)
    document = copy.deepcopy(stored.document)
    document["identity"]["content_sha256"] = "0" * 64

    tampered = type(stored)(
        storage_version=stored.storage_version,
        dataset_id=stored.dataset_id,
        path=stored.path,
        document=document,
    )

    with pytest.raises(HistoricalDatasetIntegrityError):
        HistoricalDatasetVerifier().verify(tampered)


def test_observation_count_corruption_detected(tmp_path):
    q = quality()
    identity = HistoricalDatasetIdentityBuilder().build(q)
    stored = HistoricalDatasetStore(tmp_path).save(q, identity)
    document = copy.deepcopy(stored.document)
    document["quality"]["observation_count"] = 99

    tampered = type(stored)(
        storage_version=stored.storage_version,
        dataset_id=stored.dataset_id,
        path=stored.path,
        document=document,
    )

    with pytest.raises(HistoricalDatasetIntegrityError):
        HistoricalDatasetVerifier().verify(tampered)