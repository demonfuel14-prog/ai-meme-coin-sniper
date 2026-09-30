import pytest

from python.historical_data_builder import (
    HistoricalDatasetBuildError,
    HistoricalDatasetBuilder,
    HistoricalDatasetSelection,
)
from python.historical_data_quality import HistoricalDataQualityResult
from python.historical_observation_schema import (
    CANONICAL_HISTORICAL_OBSERVATION_FIELDS,
    HISTORICAL_OBSERVATION_SCHEMA_VERSION,
)


def obs(timestamp, token="token", price=1.0):
    item = {x: None for x in CANONICAL_HISTORICAL_OBSERVATION_FIELDS}
    item.update(
        schema_version=HISTORICAL_OBSERVATION_SCHEMA_VERSION,
        timestamp=timestamp,
        chain_id="solana",
        address=token,
        pair_address="pair",
        price=price,
        source_provider="geckoterminal",
        collected_at="2026-01-03T00:00:00Z",
    )
    return item


def source():
    rows = (
        obs("2026-01-01T00:00:00Z"),
        obs("2026-01-01T00:01:00Z"),
        obs("2026-01-01T00:02:00Z"),
        obs("2026-01-01T00:03:00Z", token="other"),
    )
    return HistoricalDataQualityResult(
        observations=rows,
        quality_profile="historical_core_v1",
        feature_available_counts={"price": 4},
        observation_count=4,
    )


def selection(**changes):
    values = dict(
        chain_id="solana",
        token_address="token",
        pair_address="pair",
        start_timestamp="2026-01-01T00:01:00Z",
        end_timestamp="2026-01-01T00:02:00Z",
    )
    values.update(changes)
    return HistoricalDatasetSelection(**values)


def test_builder_selects_exact_token_pair_and_window():
    result = HistoricalDatasetBuilder().build(source(), selection())
    assert result.quality.observation_count == 2
    assert [x["timestamp"] for x in result.quality.observations] == [
        "2026-01-01T00:01:00Z",
        "2026-01-01T00:02:00Z",
    ]


def test_build_is_deterministic():
    builder = HistoricalDatasetBuilder()
    first = builder.build(source(), selection())
    second = builder.build(source(), selection())
    assert first.identity == second.identity


def test_different_window_changes_dataset_identity():
    builder = HistoricalDatasetBuilder()
    first = builder.build(source(), selection())
    second = builder.build(
        source(),
        selection(start_timestamp="2026-01-01T00:00:00Z"),
    )
    assert first.identity.dataset_id != second.identity.dataset_id


def test_empty_selection_fails_closed():
    with pytest.raises(HistoricalDatasetBuildError):
        HistoricalDatasetBuilder().build(
            source(),
            selection(token_address="missing"),
        )


def test_invalid_window_fails_closed():
    with pytest.raises(HistoricalDatasetBuildError):
        HistoricalDatasetBuilder().build(
            source(),
            selection(
                start_timestamp="2026-01-02T00:00:00Z",
                end_timestamp="2026-01-01T00:00:00Z",
            ),
        )