from python.historical_data_builder import (
    HistoricalDatasetBuildResult,
    HistoricalDatasetSelection,
)
from python.historical_data_identity import (
    HistoricalDatasetIdentityBuilder,
)
from python.historical_data_provenance import (
    HistoricalDatasetProvenanceBuilder,
)
from python.historical_data_quality import HistoricalDataQualityResult
from python.historical_observation_schema import (
    CANONICAL_HISTORICAL_OBSERVATION_FIELDS,
    HISTORICAL_OBSERVATION_SCHEMA_VERSION,
)


def dataset():
    item = {x: None for x in CANONICAL_HISTORICAL_OBSERVATION_FIELDS}
    item.update(
        schema_version=HISTORICAL_OBSERVATION_SCHEMA_VERSION,
        timestamp="2026-01-01T00:00:00Z",
        chain_id="solana",
        address="token",
        pair_address="pair",
        price=1.0,
        source_provider="geckoterminal",
        source_reference="provider-request",
        collected_at="2026-01-02T00:00:00Z",
    )
    q = HistoricalDataQualityResult(
        observations=(item,),
        quality_profile="historical_core_v1",
        feature_available_counts={"price": 1},
        observation_count=1,
    )
    identity = HistoricalDatasetIdentityBuilder().build(q)
    return HistoricalDatasetBuildResult(
        builder_version="historical_dataset_builder_v1",
        selection=HistoricalDatasetSelection(
            "solana", "token", "pair"
        ),
        quality=q,
        identity=identity,
    )


def test_provenance_is_deterministic():
    builder = HistoricalDatasetProvenanceBuilder()
    assert builder.build(dataset()) == builder.build(dataset())


def test_provenance_contains_content_hash():
    result = HistoricalDatasetProvenanceBuilder().build(dataset())
    assert result.content_sha256 == dataset().identity.content_sha256


def test_source_provider_and_reference_preserved():
    result = HistoricalDatasetProvenanceBuilder().build(dataset())
    assert result.source_providers == ("geckoterminal",)
    assert result.source_references == ("provider-request",)


def test_provenance_has_sha256():
    result = HistoricalDatasetProvenanceBuilder().build(dataset())
    assert len(result.provenance_sha256) == 64
    int(result.provenance_sha256, 16)


def test_feature_availability_preserved():
    result = HistoricalDatasetProvenanceBuilder().build(dataset())
    assert result.feature_available_counts["price"] == 1