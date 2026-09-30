from copy import deepcopy

import pytest

from python.geckoterminal_historical_data_source import (
    GECKOTERMINAL_ADAPTER_VERSION,
    GECKOTERMINAL_PROVIDER_NAME,
)
from python.historical_data_collector import (
    HistoricalDataCollectionResult,
)
from python.historical_data_normalizer import (
    HISTORICAL_DATA_NORMALIZER_VERSION,
    GeckoTerminalHistoricalNormalizer,
    HistoricalDataNormalizationError,
)
from python.historical_data_source import (
    HistoricalDataPage,
    HistoricalDataRequest,
)
from python.historical_observation_schema import (
    CANONICAL_HISTORICAL_OBSERVATION_FIELDS,
    HISTORICAL_OBSERVATION_SCHEMA_VERSION,
    REQUIRED_NON_NULL_FIELDS,
)


def make_request(**overrides):
    values = {
        "chain_id": "solana",
        "token_address": "token-123",
        "pair_address": "pair-456",
        "start_timestamp": "2026-01-01T00:00:00Z",
        "end_timestamp": "2026-01-02T00:00:00Z",
    }

    values.update(overrides)

    return HistoricalDataRequest(**values)


def make_page(
    req,
    rows,
    *,
    provider_name=GECKOTERMINAL_PROVIDER_NAME,
    adapter_version=GECKOTERMINAL_ADAPTER_VERSION,
    collected_at="2026-01-03T00:00:00Z",
    source_reference="https://provider.example/request",
    provider_meta=None,
):
    if provider_meta is None:
        provider_meta = {
            "base": {
                "address": "token-123",
                "name": "Test Token",
                "symbol": "TEST",
            },
            "quote": {
                "address": "quote-123",
                "name": "USD Coin",
                "symbol": "USDC",
            },
        }

    return HistoricalDataPage(
        provider_name=provider_name,
        adapter_version=adapter_version,
        request=req,
        collected_at=collected_at,
        raw_records=tuple(
            {"ohlcv": row}
            for row in rows
        ),
        next_cursor=None,
        source_reference=source_reference,
        raw_page_metadata={
            "provider_meta": provider_meta,
            "timeframe": "minute",
            "aggregate": 1,
            "currency": "usd",
        },
    )


def make_collection(
    req,
    pages,
    *,
    raw_records=None,
    records_truncated=False,
):
    if raw_records is None:
        raw_records = tuple(
            raw
            for page in pages
            for raw in page.raw_records
        )

    return HistoricalDataCollectionResult(
        request=req,
        pages=tuple(pages),
        raw_records=tuple(raw_records),
        stop_reason="exhausted",
        total_retries=0,
        records_truncated=records_truncated,
    )


def standard_row(
    timestamp=1767225600,
    close=1.10,
    volume=5000.0,
):
    return [
        timestamp,
        1.00,
        1.20,
        0.90,
        close,
        volume,
    ]


def normalize_one(
    *,
    row=None,
    request=None,
    provider_meta=None,
):
    req = request or make_request()

    page = make_page(
        req,
        [row or standard_row()],
        provider_meta=provider_meta,
    )

    collection = make_collection(
        req,
        [page],
    )

    result = GeckoTerminalHistoricalNormalizer().normalize(
        collection
    )

    return result, result.observations[0]


def test_normalizer_is_explicitly_versioned():
    assert (
        HISTORICAL_DATA_NORMALIZER_VERSION
        == "historical_data_normalizer_v1"
    )

    assert (
        GeckoTerminalHistoricalNormalizer.version
        == HISTORICAL_DATA_NORMALIZER_VERSION
    )


def test_one_raw_candle_produces_one_canonical_observation():
    result, observation = normalize_one()

    assert result.input_page_count == 1
    assert result.input_record_count == 1
    assert result.observation_count == 1

    assert tuple(observation.keys()) == (
        CANONICAL_HISTORICAL_OBSERVATION_FIELDS
    )


def test_canonical_schema_version_is_populated():
    _, observation = normalize_one()

    assert observation["schema_version"] == (
        HISTORICAL_OBSERVATION_SCHEMA_VERSION
    )

    assert observation["schema_version"] == (
        "historical_market_observation_v1"
    )


def test_unix_timestamp_is_normalized_to_explicit_utc():
    _, observation = normalize_one(
        row=standard_row(
            timestamp=1767225600,
        )
    )

    assert observation["timestamp"] == (
        "2026-01-01T00:00:00Z"
    )


def test_request_identity_populates_canonical_identity():
    _, observation = normalize_one()

    assert observation["chain_id"] == "solana"
    assert observation["address"] == "token-123"
    assert observation["pair_address"] == "pair-456"


def test_requested_base_token_metadata_is_normalized():
    _, observation = normalize_one()

    assert observation["name"] == "Test Token"
    assert observation["symbol"] == "TEST"
    assert observation["quote_token_address"] == "quote-123"


def test_requested_quote_token_metadata_is_normalized_correctly():
    req = make_request(
        token_address="quote-123",
    )

    provider_meta = {
        "base": {
            "address": "token-123",
            "name": "Test Token",
            "symbol": "TEST",
        },
        "quote": {
            "address": "quote-123",
            "name": "USD Coin",
            "symbol": "USDC",
        },
    }

    _, observation = normalize_one(
        request=req,
        provider_meta=provider_meta,
    )

    assert observation["address"] == "quote-123"
    assert observation["name"] == "USD Coin"
    assert observation["symbol"] == "USDC"
    assert observation["quote_token_address"] == "token-123"


def test_ohlcv_close_becomes_canonical_price():
    _, observation = normalize_one(
        row=standard_row(
            close="1.2345",
        )
    )

    assert observation["price"] == pytest.approx(1.2345)


def test_missing_close_remains_explicit_none():
    _, observation = normalize_one(
        row=standard_row(
            close=None,
        )
    )

    assert observation["price"] is None


def test_raw_candle_volume_is_not_falsely_relabelled():
    _, observation = normalize_one(
        row=standard_row(
            volume=987654.321,
        )
    )

    assert observation["volume_5m_usd"] is None
    assert observation["volume_1h_usd"] is None
    assert observation["volume_6h_usd"] is None
    assert observation["volume_24h_usd"] is None


def test_unavailable_market_features_remain_explicit_none():
    _, observation = normalize_one()

    expected_none = (
        "dex_id",
        "price_native",
        "liquidity_usd",
        "buys_5m",
        "sells_5m",
        "buys_1h",
        "sells_1h",
        "buys_6h",
        "sells_6h",
        "buys_24h",
        "sells_24h",
        "transactions_5m",
        "transactions_1h",
        "transactions_6h",
        "transactions_24h",
        "fdv_usd",
        "market_cap_usd",
        "pair_created_at",
    )

    for field in expected_none:
        assert observation[field] is None


def test_required_non_null_canonical_fields_are_populated():
    _, observation = normalize_one()

    for field in REQUIRED_NON_NULL_FIELDS:
        assert observation[field] is not None


def test_observation_provenance_is_preserved():
    _, observation = normalize_one()

    assert observation["source_provider"] == "geckoterminal"
    assert observation["source_reference"] == (
        "https://provider.example/request"
    )
    assert observation["collected_at"] == (
        "2026-01-03T00:00:00Z"
    )


def test_page_specific_provenance_is_preserved_across_pages():
    req = make_request()

    first = make_page(
        req,
        [standard_row(1767225600)],
        collected_at="2026-01-03T00:00:00Z",
        source_reference="https://provider.example/page1",
    )

    second = make_page(
        req,
        [standard_row(1767225540)],
        collected_at="2026-01-03T00:01:00Z",
        source_reference="https://provider.example/page2",
    )

    result = GeckoTerminalHistoricalNormalizer().normalize(
        make_collection(
            req,
            [first, second],
        )
    )

    assert result.observation_count == 2

    assert result.observations[0]["source_reference"] == (
        "https://provider.example/page1"
    )

    assert result.observations[0]["collected_at"] == (
        "2026-01-03T00:00:00Z"
    )

    assert result.observations[1]["source_reference"] == (
        "https://provider.example/page2"
    )

    assert result.observations[1]["collected_at"] == (
        "2026-01-03T00:01:00Z"
    )


def test_step7_record_bound_is_respected_during_normalization():
    req = make_request()

    page = make_page(
        req,
        [
            standard_row(1767225600),
            standard_row(1767225540),
            standard_row(1767225480),
            standard_row(1767225420),
        ],
    )

    bounded_records = page.raw_records[:3]

    collection = make_collection(
        req,
        [page],
        raw_records=bounded_records,
        records_truncated=True,
    )

    result = GeckoTerminalHistoricalNormalizer().normalize(
        collection
    )

    assert result.input_record_count == 3
    assert result.observation_count == 3

    # Complete raw provider page still exists separately.
    assert len(page.raw_records) == 4


def test_step8_preserves_input_order_without_sorting():
    req = make_request()

    page = make_page(
        req,
        [
            standard_row(1767225480),
            standard_row(1767225600),
            standard_row(1767225540),
        ],
    )

    result = GeckoTerminalHistoricalNormalizer().normalize(
        make_collection(req, [page])
    )

    assert [
        item["timestamp"]
        for item in result.observations
    ] == [
        "2025-12-31T23:58:00Z",
        "2026-01-01T00:00:00Z",
        "2025-12-31T23:59:00Z",
    ]


def test_step8_preserves_duplicates_for_step9_to_handle():
    req = make_request()

    duplicate = standard_row(1767225600)

    page = make_page(
        req,
        [
            duplicate,
            list(duplicate),
        ],
    )

    result = GeckoTerminalHistoricalNormalizer().normalize(
        make_collection(req, [page])
    )

    assert result.observation_count == 2

    assert (
        result.observations[0]["timestamp"]
        == result.observations[1]["timestamp"]
    )


def test_raw_provider_evidence_is_not_mutated():
    req = make_request()

    page = make_page(
        req,
        [standard_row()],
    )

    before = deepcopy(page.raw_records)

    GeckoTerminalHistoricalNormalizer().normalize(
        make_collection(req, [page])
    )

    assert page.raw_records == before


def test_collection_record_sequence_mismatch_fails_closed():
    req = make_request()

    page = make_page(
        req,
        [standard_row()],
    )

    mismatched = (
        {
            "ohlcv": standard_row(
                timestamp=1767225540,
            )
        },
    )

    collection = make_collection(
        req,
        [page],
        raw_records=mismatched,
    )

    with pytest.raises(
        HistoricalDataNormalizationError,
        match="raw-record sequence",
    ):
        GeckoTerminalHistoricalNormalizer().normalize(
            collection
        )


def test_wrong_provider_fails_closed():
    req = make_request()

    page = make_page(
        req,
        [standard_row()],
        provider_name="unexpected-provider",
    )

    with pytest.raises(
        HistoricalDataNormalizationError,
        match="provider",
    ):
        GeckoTerminalHistoricalNormalizer().normalize(
            make_collection(req, [page])
        )


def test_wrong_adapter_version_fails_closed():
    req = make_request()

    page = make_page(
        req,
        [standard_row()],
        adapter_version="future-unreviewed-version",
    )

    with pytest.raises(
        HistoricalDataNormalizationError,
        match="Unsupported",
    ):
        GeckoTerminalHistoricalNormalizer().normalize(
            make_collection(req, [page])
        )


def test_malformed_raw_record_fails_closed():
    req = make_request()

    page = HistoricalDataPage(
        provider_name=GECKOTERMINAL_PROVIDER_NAME,
        adapter_version=GECKOTERMINAL_ADAPTER_VERSION,
        request=req,
        collected_at="2026-01-03T00:00:00Z",
        raw_records=(
            {"wrong": "shape"},
        ),
    )

    with pytest.raises(
        HistoricalDataNormalizationError,
        match="missing OHLCV",
    ):
        GeckoTerminalHistoricalNormalizer().normalize(
            make_collection(req, [page])
        )


def test_short_ohlcv_row_fails_closed():
    req = make_request()

    page = make_page(
        req,
        [
            [1767225600, 1.0, 1.1],
        ],
    )

    with pytest.raises(
        HistoricalDataNormalizationError,
        match="fewer than six",
    ):
        GeckoTerminalHistoricalNormalizer().normalize(
            make_collection(req, [page])
        )


@pytest.mark.parametrize(
    "timestamp",
    [
        None,
        True,
        "not-a-time",
        -1,
        0,
    ],
)
def test_invalid_timestamp_fails_closed(timestamp):
    req = make_request()

    page = make_page(
        req,
        [
            standard_row(
                timestamp=timestamp,
            )
        ],
    )

    with pytest.raises(
        HistoricalDataNormalizationError
    ):
        GeckoTerminalHistoricalNormalizer().normalize(
            make_collection(req, [page])
        )


@pytest.mark.parametrize(
    "price",
    [
        True,
        "not-a-price",
        float("inf"),
        float("-inf"),
        float("nan"),
    ],
)
def test_invalid_close_price_fails_closed(price):
    req = make_request()

    page = make_page(
        req,
        [
            standard_row(
                close=price,
            )
        ],
    )

    with pytest.raises(
        HistoricalDataNormalizationError
    ):
        GeckoTerminalHistoricalNormalizer().normalize(
            make_collection(req, [page])
        )


def test_missing_required_pair_identity_fails_closed():
    req = make_request(
        pair_address=None,
    )

    collection = HistoricalDataCollectionResult(
        request=req,
        pages=(),
        raw_records=(),
        stop_reason="exhausted",
        total_retries=0,
        records_truncated=False,
    )

    with pytest.raises(
        HistoricalDataNormalizationError,
        match="pair_address",
    ):
        GeckoTerminalHistoricalNormalizer().normalize(
            collection
        )


def test_page_request_mismatch_fails_closed():
    collection_request = make_request()

    different_request = make_request(
        token_address="different-token",
    )

    page = make_page(
        different_request,
        [standard_row()],
    )

    collection = HistoricalDataCollectionResult(
        request=collection_request,
        pages=(page,),
        raw_records=page.raw_records,
        stop_reason="exhausted",
        total_retries=0,
        records_truncated=False,
    )

    with pytest.raises(
        HistoricalDataNormalizationError,
        match="does not match",
    ):
        GeckoTerminalHistoricalNormalizer().normalize(
            collection
        )


def test_empty_collection_normalizes_deterministically():
    req = make_request()

    collection = HistoricalDataCollectionResult(
        request=req,
        pages=(),
        raw_records=(),
        stop_reason="exhausted",
        total_retries=0,
        records_truncated=False,
    )

    result = GeckoTerminalHistoricalNormalizer().normalize(
        collection
    )

    assert result.observations == ()
    assert result.input_page_count == 0
    assert result.input_record_count == 0
    assert result.observation_count == 0


def test_normalizer_has_zero_storage_trading_or_champion_authority():
    import python.historical_data_normalizer as module

    public_names = {
        name.lower()
        for name in module.__all__
    }

    forbidden = (
        "storage",
        "wallet",
        "trade",
        "execution",
        "champion",
        "challenger",
        "promotion",
        "rollback",
        "private_key",
    )

    for name in public_names:
        for fragment in forbidden:
            assert fragment not in name