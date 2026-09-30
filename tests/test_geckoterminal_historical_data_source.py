from datetime import datetime, timezone
import inspect

import pytest
import requests

import python.geckoterminal_historical_data_source as gt_module
from python.geckoterminal_historical_data_source import (
    GECKOTERMINAL_ADAPTER_VERSION,
    GECKOTERMINAL_API_VERSION,
    GECKOTERMINAL_PROVIDER_NAME,
    GeckoTerminalHistoricalDataSource,
)
from python.historical_data_source import (
    HistoricalDataRequest,
    HistoricalDataSourceAdapter,
    HistoricalDataSourceResponseError,
    HistoricalDataSourceUnavailableError,
)


class FakeResponse:
    def __init__(
        self,
        payload=None,
        *,
        status_code=200,
        json_error=None,
    ):
        self._payload = payload
        self.status_code = status_code
        self._json_error = json_error

    def json(self):
        if self._json_error is not None:
            raise self._json_error

        return self._payload


def valid_payload():
    return {
        "data": {
            "id": "solana_pair-456_minute_1",
            "type": "ohlcv_request_response",
            "attributes": {
                "ohlcv_list": [
                    [
                        1767225600,
                        1.0,
                        1.2,
                        0.9,
                        1.1,
                        5000.0,
                    ],
                    [
                        1767225540,
                        0.9,
                        1.1,
                        0.8,
                        1.0,
                        4500.0,
                    ],
                ],
            },
        },
        "meta": {
            "base": {
                "address": "token-123",
                "symbol": "TEST",
            },
            "quote": {
                "address": "quote-123",
                "symbol": "USDC",
            },
        },
    }


def make_request(**overrides):
    values = {
        "chain_id": "solana",
        "token_address": "token-123",
        "pair_address": "pair-456",
        "start_timestamp": "2025-12-31T23:00:00Z",
        "end_timestamp": "2026-01-01T01:00:00Z",
    }

    values.update(overrides)

    return HistoricalDataRequest(**values)


def fixed_clock():
    return datetime(
        2026,
        1,
        2,
        3,
        4,
        5,
        tzinfo=timezone.utc,
    )


def test_adapter_identity_is_explicitly_versioned():
    adapter = GeckoTerminalHistoricalDataSource(
        http_get=lambda *args, **kwargs: None
    )

    assert isinstance(adapter, HistoricalDataSourceAdapter)
    assert adapter.provider_name == GECKOTERMINAL_PROVIDER_NAME
    assert adapter.provider_name == "geckoterminal"
    assert adapter.adapter_version == GECKOTERMINAL_ADAPTER_VERSION
    assert adapter.adapter_version == "geckoterminal_ohlcv_v1"


def test_fetch_page_builds_expected_provider_request():
    calls = []

    def fake_get(url, **kwargs):
        calls.append((url, kwargs))
        return FakeResponse(valid_payload())

    adapter = GeckoTerminalHistoricalDataSource(
        http_get=fake_get,
        clock=fixed_clock,
    )

    page = adapter.fetch_page(make_request())

    assert len(calls) == 1

    url, kwargs = calls[0]

    assert url == (
        "https://api.geckoterminal.com/api/v2"
        "/networks/solana"
        "/pools/pair-456"
        "/ohlcv/minute"
    )

    assert kwargs["params"]["aggregate"] == 1
    assert kwargs["params"]["limit"] == 1000
    assert kwargs["params"]["currency"] == "usd"
    assert kwargs["params"]["token"] == "token-123"
    assert kwargs["params"]["before_timestamp"] == 1767229200

    assert kwargs["headers"]["Accept"] == (
        f"application/json;version={GECKOTERMINAL_API_VERSION}"
    )

    assert kwargs["timeout"] == 15.0

    assert page.provider_name == "geckoterminal"
    assert page.adapter_version == "geckoterminal_ohlcv_v1"
    assert page.collected_at == "2026-01-02T03:04:05Z"


def test_raw_provider_ohlcv_rows_are_preserved_without_normalization():
    original_payload = valid_payload()

    def fake_get(*args, **kwargs):
        return FakeResponse(original_payload)

    adapter = GeckoTerminalHistoricalDataSource(
        http_get=fake_get,
        clock=fixed_clock,
    )

    page = adapter.fetch_page(make_request())

    expected_rows = original_payload["data"]["attributes"]["ohlcv_list"]

    assert len(page.raw_records) == 2
    assert page.raw_records[0]["ohlcv"] == expected_rows[0]
    assert page.raw_records[1]["ohlcv"] == expected_rows[1]

    assert "timestamp" not in page.raw_records[0]
    assert "price" not in page.raw_records[0]
    assert "liquidity_usd" not in page.raw_records[0]
    assert "volume_24h_usd" not in page.raw_records[0]


def test_provider_metadata_is_preserved_separately():
    adapter = GeckoTerminalHistoricalDataSource(
        http_get=lambda *args, **kwargs: FakeResponse(valid_payload()),
        clock=fixed_clock,
    )

    page = adapter.fetch_page(make_request())

    metadata = page.raw_page_metadata

    assert metadata["provider_payload_id"] == (
        "solana_pair-456_minute_1"
    )
    assert metadata["provider_payload_type"] == (
        "ohlcv_request_response"
    )
    assert metadata["provider_meta"]["base"]["address"] == "token-123"
    assert metadata["provider_ohlcv_path"] == (
        "data.attributes.ohlcv_list"
    )
    assert metadata["requested_pair_address"] == "pair-456"


def test_source_reference_contains_provider_request_provenance():
    adapter = GeckoTerminalHistoricalDataSource(
        http_get=lambda *args, **kwargs: FakeResponse(valid_payload()),
        clock=fixed_clock,
    )

    page = adapter.fetch_page(make_request())

    assert page.source_reference.startswith(
        "https://api.geckoterminal.com/api/v2/"
    )
    assert "aggregate=1" in page.source_reference
    assert "limit=1000" in page.source_reference
    assert "currency=usd" in page.source_reference
    assert "token=token-123" in page.source_reference
    assert "before_timestamp=1767229200" in page.source_reference


def test_cursor_is_used_as_provider_before_timestamp():
    captured = {}

    def fake_get(url, **kwargs):
        captured.update(kwargs["params"])
        return FakeResponse(valid_payload())

    adapter = GeckoTerminalHistoricalDataSource(
        http_get=fake_get,
        clock=fixed_clock,
    )

    adapter.fetch_page(
        make_request(),
        cursor="1767220000",
    )

    assert captured["before_timestamp"] == 1767220000


def test_adapter_exposes_next_cursor_without_following_it():
    call_count = 0

    def fake_get(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        return FakeResponse(valid_payload())

    adapter = GeckoTerminalHistoricalDataSource(
        http_get=fake_get,
        clock=fixed_clock,
    )

    page = adapter.fetch_page(
        make_request(
            start_timestamp="2025-12-31T00:00:00Z",
        )
    )

    assert call_count == 1
    assert page.next_cursor == str(1767225540 - 1)


def test_adapter_does_not_offer_cursor_after_start_boundary_reached():
    adapter = GeckoTerminalHistoricalDataSource(
        http_get=lambda *args, **kwargs: FakeResponse(valid_payload()),
        clock=fixed_clock,
    )

    page = adapter.fetch_page(
        make_request(
            start_timestamp="2026-01-01T00:00:00Z",
        )
    )

    assert page.next_cursor is None


def test_pair_address_is_required_for_pool_ohlcv():
    adapter = GeckoTerminalHistoricalDataSource(
        http_get=lambda *args, **kwargs: FakeResponse(valid_payload()),
        clock=fixed_clock,
    )

    with pytest.raises(ValueError, match="pair_address"):
        adapter.fetch_page(
            make_request(pair_address=None)
        )


def test_naive_historical_timestamp_fails_closed():
    adapter = GeckoTerminalHistoricalDataSource(
        http_get=lambda *args, **kwargs: FakeResponse(valid_payload()),
        clock=fixed_clock,
    )

    with pytest.raises(ValueError, match="explicit UTC offset"):
        adapter.fetch_page(
            make_request(
                start_timestamp="2026-01-01T00:00:00",
            )
        )


def test_invalid_time_window_fails_closed():
    adapter = GeckoTerminalHistoricalDataSource(
        http_get=lambda *args, **kwargs: FakeResponse(valid_payload()),
        clock=fixed_clock,
    )

    with pytest.raises(
        ValueError,
        match="start_timestamp must be earlier",
    ):
        adapter.fetch_page(
            make_request(
                start_timestamp="2026-01-02T00:00:00Z",
                end_timestamp="2026-01-01T00:00:00Z",
            )
        )


def test_invalid_cursor_fails_closed_before_network_call():
    called = False

    def fake_get(*args, **kwargs):
        nonlocal called
        called = True
        return FakeResponse(valid_payload())

    adapter = GeckoTerminalHistoricalDataSource(
        http_get=fake_get,
        clock=fixed_clock,
    )

    with pytest.raises(ValueError, match="Unix timestamp"):
        adapter.fetch_page(
            make_request(),
            cursor="not-a-timestamp",
        )

    assert called is False


def test_network_failure_becomes_standard_unavailable_error():
    call_count = 0

    def fake_get(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        raise requests.ConnectionError("offline")

    adapter = GeckoTerminalHistoricalDataSource(
        http_get=fake_get,
        clock=fixed_clock,
    )

    with pytest.raises(HistoricalDataSourceUnavailableError):
        adapter.fetch_page(make_request())

    # Step 6 performs one request only.
    # Retry/backoff belongs to Step 7.
    assert call_count == 1


@pytest.mark.parametrize("status_code", [429, 500, 502, 503])
def test_rate_limit_and_server_failures_are_unavailable(status_code):
    adapter = GeckoTerminalHistoricalDataSource(
        http_get=lambda *args, **kwargs: FakeResponse(
            {},
            status_code=status_code,
        ),
        clock=fixed_clock,
    )

    with pytest.raises(HistoricalDataSourceUnavailableError):
        adapter.fetch_page(make_request())


@pytest.mark.parametrize("status_code", [400, 401, 403, 404])
def test_non_success_client_responses_fail_closed(status_code):
    adapter = GeckoTerminalHistoricalDataSource(
        http_get=lambda *args, **kwargs: FakeResponse(
            {},
            status_code=status_code,
        ),
        clock=fixed_clock,
    )

    with pytest.raises(HistoricalDataSourceResponseError):
        adapter.fetch_page(make_request())


def test_invalid_json_fails_closed():
    adapter = GeckoTerminalHistoricalDataSource(
        http_get=lambda *args, **kwargs: FakeResponse(
            json_error=ValueError("bad json"),
        ),
        clock=fixed_clock,
    )

    with pytest.raises(
        HistoricalDataSourceResponseError,
        match="invalid JSON",
    ):
        adapter.fetch_page(make_request())


@pytest.mark.parametrize(
    "payload",
    [
        [],
        {},
        {"data": []},
        {"data": {}},
        {"data": {"attributes": []}},
        {"data": {"attributes": {}}},
        {"data": {"attributes": {"ohlcv_list": {}}}},
    ],
)
def test_malformed_provider_envelope_fails_closed(payload):
    adapter = GeckoTerminalHistoricalDataSource(
        http_get=lambda *args, **kwargs: FakeResponse(payload),
        clock=fixed_clock,
    )

    with pytest.raises(HistoricalDataSourceResponseError):
        adapter.fetch_page(make_request())


@pytest.mark.parametrize(
    "row",
    [
        "not-an-array",
        [],
        [1767225600, 1, 2],
        [None, 1, 2, 3, 4, 5],
        [True, 1, 2, 3, 4, 5],
        ["bad-time", 1, 2, 3, 4, 5],
    ],
)
def test_malformed_ohlcv_rows_fail_closed(row):
    payload = valid_payload()
    payload["data"]["attributes"]["ohlcv_list"] = [row]

    adapter = GeckoTerminalHistoricalDataSource(
        http_get=lambda *args, **kwargs: FakeResponse(payload),
        clock=fixed_clock,
    )

    with pytest.raises(HistoricalDataSourceResponseError):
        adapter.fetch_page(make_request())


def test_adapter_module_does_not_normalize_into_canonical_schema():
    source = inspect.getsource(gt_module)

    assert "historical_observation_schema" not in source
    assert "CANONICAL_HISTORICAL_OBSERVATION_FIELDS" not in source


def test_adapter_has_no_champion_wallet_or_execution_authority():
    public_names = {
        name.lower()
        for name in gt_module.__all__
    }

    forbidden = (
        "champion",
        "challenger",
        "promotion",
        "rollback",
        "wallet",
        "private_key",
        "submit_trade",
        "execute_trade",
    )

    for public_name in public_names:
        for fragment in forbidden:
            assert fragment not in public_name