from dataclasses import replace

import pytest

from python.historical_data_integrity import (
    HISTORICAL_DATA_INTEGRITY_VERSION,
    HistoricalDuplicateConflictError,
    HistoricalObservationIntegrity,
    HistoricalTimestampError,
)
from python.historical_data_normalizer import HistoricalNormalizationResult
from python.historical_observation_schema import (
    CANONICAL_HISTORICAL_OBSERVATION_FIELDS,
    HISTORICAL_OBSERVATION_SCHEMA_VERSION,
)


def observation(timestamp, price=1.0, reference="ref"):
    item = {
        field: None
        for field in CANONICAL_HISTORICAL_OBSERVATION_FIELDS
    }
    item.update(
        schema_version=HISTORICAL_OBSERVATION_SCHEMA_VERSION,
        timestamp=timestamp,
        chain_id="solana",
        address="token",
        pair_address="pair",
        price=price,
        source_provider="geckoterminal",
        source_reference=reference,
        collected_at="2026-01-03T00:00:00Z",
    )
    return item


def result(*items):
    return HistoricalNormalizationResult(
        normalizer_version="historical_data_normalizer_v1",
        source_provider="geckoterminal",
        source_adapter_version="geckoterminal_ohlcv_v1",
        observations=tuple(items),
        input_page_count=1,
        input_record_count=len(items),
    )


def test_version():
    assert HISTORICAL_DATA_INTEGRITY_VERSION == "historical_data_integrity_v1"


def test_unsorted_input_becomes_chronological():
    processed = HistoricalObservationIntegrity().process(
        result(
            observation("2026-01-01T00:02:00Z"),
            observation("2026-01-01T00:00:00Z"),
            observation("2026-01-01T00:01:00Z"),
        )
    )
    assert [x["timestamp"] for x in processed.observations] == [
        "2026-01-01T00:00:00Z",
        "2026-01-01T00:01:00Z",
        "2026-01-01T00:02:00Z",
    ]
    assert processed.input_was_chronological is False


def test_chronological_input_is_reported():
    processed = HistoricalObservationIntegrity().process(
        result(
            observation("2026-01-01T00:00:00Z"),
            observation("2026-01-01T00:01:00Z"),
        )
    )
    assert processed.input_was_chronological is True


def test_exact_duplicate_removed():
    first = observation("2026-01-01T00:00:00Z")
    duplicate = dict(first)
    processed = HistoricalObservationIntegrity().process(
        result(first, duplicate)
    )
    assert processed.observation_count == 1
    assert processed.duplicate_count == 1


def test_duplicate_with_different_collection_reference_is_deduplicated():
    first = observation("2026-01-01T00:00:00Z", reference="page1")
    duplicate = observation("2026-01-01T00:00:00Z", reference="page2")
    duplicate["collected_at"] = "2026-01-03T00:01:00Z"
    processed = HistoricalObservationIntegrity().process(
        result(first, duplicate)
    )
    assert processed.observation_count == 1
    assert processed.duplicate_count == 1


def test_conflicting_duplicate_fails_closed():
    with pytest.raises(HistoricalDuplicateConflictError):
        HistoricalObservationIntegrity().process(
            result(
                observation("2026-01-01T00:00:00Z", price=1.0),
                observation("2026-01-01T00:00:00Z", price=2.0),
            )
        )


@pytest.mark.parametrize(
    "bad",
    [
        "2026-01-01T00:00:00",
        "not-a-time",
        "",
        None,
    ],
)
def test_invalid_timestamp_fails_closed(bad):
    with pytest.raises(HistoricalTimestampError):
        HistoricalObservationIntegrity().process(
            result(observation(bad))
        )


def test_empty_input_is_deterministic():
    processed = HistoricalObservationIntegrity().process(result())
    assert processed.observations == ()
    assert processed.duplicate_count == 0
    assert processed.input_was_chronological is True