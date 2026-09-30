from datetime import datetime, timezone

import pytest

from python.geckoterminal_historical_data_source import (
    GeckoTerminalHistoricalDataSource,
)
from python.historical_data_collector import (
    HISTORICAL_DATA_COLLECTOR_VERSION,
    HistoricalCollectionConfig,
    HistoricalDataCollectionError,
    HistoricalDataCollector,
    HistoricalDataCursorCycleError,
)
from python.historical_data_source import (
    HistoricalDataPage,
    HistoricalDataRequest,
    HistoricalDataSourceAdapter,
    HistoricalDataSourceRateLimitError,
    HistoricalDataSourceResponseError,
    HistoricalDataSourceUnavailableError,
)


def request():
    return HistoricalDataRequest(
        chain_id="solana",
        token_address="token-123",
        pair_address="pair-456",
        start_timestamp="2026-01-01T00:00:00Z",
        end_timestamp="2026-01-02T00:00:00Z",
    )


def page(
    req,
    *,
    records=(),
    cursor=None,
):
    return HistoricalDataPage(
        provider_name="fake-provider",
        adapter_version="fake-v1",
        request=req,
        collected_at="2026-01-03T00:00:00Z",
        raw_records=tuple(records),
        next_cursor=cursor,
    )


class ScriptedAdapter(HistoricalDataSourceAdapter):
    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    @property
    def provider_name(self):
        return "fake-provider"

    @property
    def adapter_version(self):
        return "fake-v1"

    def fetch_page(self, request, cursor=None):
        self.calls.append(cursor)

        if not self.script:
            raise AssertionError("unexpected provider call")

        action = self.script.pop(0)

        if isinstance(action, BaseException):
            raise action

        return action


def test_collector_is_explicitly_versioned():
    assert (
        HISTORICAL_DATA_COLLECTOR_VERSION
        == "historical_data_collector_v1"
    )


def test_collection_config_has_hard_default_bounds():
    config = HistoricalCollectionConfig()

    assert config.max_pages == 25
    assert config.max_records == 25_000
    assert config.max_retries_per_page == 3
    assert config.base_backoff_seconds == 0.5
    assert config.max_backoff_seconds == 30.0
    assert config.respect_retry_after is True


@pytest.mark.parametrize(
    "kwargs",
    [
        {"max_pages": 0},
        {"max_pages": -1},
        {"max_records": 0},
        {"max_records": -1},
        {"max_retries_per_page": -1},
        {"base_backoff_seconds": -0.1},
        {
            "base_backoff_seconds": 5.0,
            "max_backoff_seconds": 4.0,
        },
    ],
)
def test_invalid_collection_bounds_fail_closed(kwargs):
    with pytest.raises(ValueError):
        HistoricalCollectionConfig(**kwargs)


def test_single_page_collection_stops_when_provider_is_exhausted():
    req = request()

    adapter = ScriptedAdapter(
        [
            page(
                req,
                records=(
                    {"raw": 1},
                    {"raw": 2},
                ),
                cursor=None,
            )
        ]
    )

    collector = HistoricalDataCollector(adapter)

    result = collector.collect(req)

    assert adapter.calls == [None]
    assert result.page_count == 1
    assert result.record_count == 2
    assert result.raw_records == (
        {"raw": 1},
        {"raw": 2},
    )
    assert result.stop_reason == "exhausted"
    assert result.total_retries == 0
    assert result.records_truncated is False


def test_collector_follows_provider_cursors_in_order():
    req = request()

    adapter = ScriptedAdapter(
        [
            page(
                req,
                records=({"page": 1},),
                cursor="cursor-1",
            ),
            page(
                req,
                records=({"page": 2},),
                cursor="cursor-2",
            ),
            page(
                req,
                records=({"page": 3},),
                cursor=None,
            ),
        ]
    )

    collector = HistoricalDataCollector(adapter)

    result = collector.collect(req)

    assert adapter.calls == [
        None,
        "cursor-1",
        "cursor-2",
    ]

    assert result.raw_records == (
        {"page": 1},
        {"page": 2},
        {"page": 3},
    )

    assert result.stop_reason == "exhausted"


def test_page_limit_stops_collection_before_another_request():
    req = request()

    adapter = ScriptedAdapter(
        [
            page(
                req,
                records=({"page": 1},),
                cursor="cursor-1",
            ),
            page(
                req,
                records=({"page": 2},),
                cursor="cursor-2",
            ),
        ]
    )

    collector = HistoricalDataCollector(
        adapter,
        config=HistoricalCollectionConfig(
            max_pages=2,
            max_records=100,
        ),
    )

    result = collector.collect(req)

    assert adapter.calls == [
        None,
        "cursor-1",
    ]

    assert result.page_count == 2
    assert result.stop_reason == "page_limit"


def test_record_limit_never_exposes_more_than_configured_bound():
    req = request()

    provider_page = page(
        req,
        records=(
            {"raw": 1},
            {"raw": 2},
            {"raw": 3},
            {"raw": 4},
        ),
        cursor="more-data",
    )

    adapter = ScriptedAdapter([provider_page])

    collector = HistoricalDataCollector(
        adapter,
        config=HistoricalCollectionConfig(
            max_pages=10,
            max_records=3,
        ),
    )

    result = collector.collect(req)

    assert result.record_count == 3
    assert result.raw_records == (
        {"raw": 1},
        {"raw": 2},
        {"raw": 3},
    )

    # Full provider page remains intact for provenance.
    assert len(result.pages[0].raw_records) == 4

    assert result.stop_reason == "record_limit"
    assert result.records_truncated is True
    assert adapter.calls == [None]


def test_exact_record_limit_is_bounded_without_truncating_page():
    req = request()

    adapter = ScriptedAdapter(
        [
            page(
                req,
                records=(
                    {"raw": 1},
                    {"raw": 2},
                ),
                cursor="more-data",
            )
        ]
    )

    collector = HistoricalDataCollector(
        adapter,
        config=HistoricalCollectionConfig(
            max_pages=10,
            max_records=2,
        ),
    )

    result = collector.collect(req)

    assert result.record_count == 2
    assert result.stop_reason == "record_limit"
    assert result.records_truncated is False


def test_repeated_cursor_fails_closed_instead_of_looping():
    req = request()

    adapter = ScriptedAdapter(
        [
            page(
                req,
                records=({"page": 1},),
                cursor="cursor-1",
            ),
            page(
                req,
                records=({"page": 2},),
                cursor="cursor-1",
            ),
        ]
    )

    collector = HistoricalDataCollector(adapter)

    with pytest.raises(
        HistoricalDataCursorCycleError,
        match="cursor cycle",
    ):
        collector.collect(req)

    assert adapter.calls == [
        None,
        "cursor-1",
    ]


def test_multi_cursor_cycle_fails_closed():
    req = request()

    adapter = ScriptedAdapter(
        [
            page(req, cursor="cursor-a"),
            page(req, cursor="cursor-b"),
            page(req, cursor="cursor-a"),
        ]
    )

    collector = HistoricalDataCollector(adapter)

    with pytest.raises(HistoricalDataCursorCycleError):
        collector.collect(req)


def test_transient_unavailable_errors_use_exponential_backoff():
    req = request()

    adapter = ScriptedAdapter(
        [
            HistoricalDataSourceUnavailableError("temporary-1"),
            HistoricalDataSourceUnavailableError("temporary-2"),
            page(
                req,
                records=({"ok": True},),
            ),
        ]
    )

    sleeps = []

    collector = HistoricalDataCollector(
        adapter,
        config=HistoricalCollectionConfig(
            base_backoff_seconds=0.5,
            max_backoff_seconds=10.0,
        ),
        sleep=sleeps.append,
    )

    result = collector.collect(req)

    assert sleeps == [0.5, 1.0]
    assert result.total_retries == 2
    assert result.record_count == 1


def test_rate_limit_honors_retry_after_when_larger_than_backoff():
    req = request()

    adapter = ScriptedAdapter(
        [
            HistoricalDataSourceRateLimitError(
                "rate limited",
                retry_after_seconds=4.0,
            ),
            page(req, records=({"ok": True},)),
        ]
    )

    sleeps = []

    collector = HistoricalDataCollector(
        adapter,
        config=HistoricalCollectionConfig(
            base_backoff_seconds=0.5,
            max_backoff_seconds=10.0,
        ),
        sleep=sleeps.append,
    )

    result = collector.collect(req)

    assert sleeps == [4.0]
    assert result.total_retries == 1


def test_retry_after_can_never_bypass_max_backoff_bound():
    req = request()

    adapter = ScriptedAdapter(
        [
            HistoricalDataSourceRateLimitError(
                "rate limited",
                retry_after_seconds=500.0,
            ),
            page(req),
        ]
    )

    sleeps = []

    collector = HistoricalDataCollector(
        adapter,
        config=HistoricalCollectionConfig(
            base_backoff_seconds=0.5,
            max_backoff_seconds=5.0,
        ),
        sleep=sleeps.append,
    )

    collector.collect(req)

    assert sleeps == [5.0]


def test_retry_after_can_be_disabled_by_configuration():
    req = request()

    adapter = ScriptedAdapter(
        [
            HistoricalDataSourceRateLimitError(
                "rate limited",
                retry_after_seconds=10.0,
            ),
            page(req),
        ]
    )

    sleeps = []

    collector = HistoricalDataCollector(
        adapter,
        config=HistoricalCollectionConfig(
            base_backoff_seconds=0.5,
            max_backoff_seconds=20.0,
            respect_retry_after=False,
        ),
        sleep=sleeps.append,
    )

    collector.collect(req)

    assert sleeps == [0.5]


def test_retry_budget_is_hard_bounded():
    req = request()

    adapter = ScriptedAdapter(
        [
            HistoricalDataSourceUnavailableError("failure-1"),
            HistoricalDataSourceUnavailableError("failure-2"),
            HistoricalDataSourceUnavailableError("failure-3"),
        ]
    )

    sleeps = []

    collector = HistoricalDataCollector(
        adapter,
        config=HistoricalCollectionConfig(
            max_retries_per_page=2,
            base_backoff_seconds=1.0,
            max_backoff_seconds=10.0,
        ),
        sleep=sleeps.append,
    )

    with pytest.raises(
        HistoricalDataSourceUnavailableError,
        match="failure-3",
    ):
        collector.collect(req)

    assert sleeps == [1.0, 2.0]
    assert len(adapter.calls) == 3


def test_response_errors_are_not_retried():
    req = request()

    adapter = ScriptedAdapter(
        [
            HistoricalDataSourceResponseError(
                "malformed provider response"
            )
        ]
    )

    sleeps = []

    collector = HistoricalDataCollector(
        adapter,
        sleep=sleeps.append,
    )

    with pytest.raises(HistoricalDataSourceResponseError):
        collector.collect(req)

    assert sleeps == []
    assert len(adapter.calls) == 1


def test_non_page_provider_result_fails_closed():
    req = request()

    adapter = ScriptedAdapter(
        [
            {"not": "a HistoricalDataPage"}
        ]
    )

    collector = HistoricalDataCollector(adapter)

    with pytest.raises(
        HistoricalDataCollectionError,
        match="non-HistoricalDataPage",
    ):
        collector.collect(req)


def test_geckoterminal_429_preserves_numeric_retry_after():
    class RateLimitedResponse:
        status_code = 429
        headers = {
            "Retry-After": "2.5",
        }

        def json(self):
            return {}

    adapter = GeckoTerminalHistoricalDataSource(
        http_get=lambda *args, **kwargs: RateLimitedResponse(),
        clock=lambda: datetime(
            2026,
            1,
            2,
            tzinfo=timezone.utc,
        ),
    )

    with pytest.raises(
        HistoricalDataSourceRateLimitError
    ) as exc_info:
        adapter.fetch_page(request())

    assert exc_info.value.retry_after_seconds == 2.5


def test_geckoterminal_invalid_retry_after_remains_safe():
    class RateLimitedResponse:
        status_code = 429
        headers = {
            "Retry-After": "not-a-number",
        }

        def json(self):
            return {}

    adapter = GeckoTerminalHistoricalDataSource(
        http_get=lambda *args, **kwargs: RateLimitedResponse(),
    )

    with pytest.raises(
        HistoricalDataSourceRateLimitError
    ) as exc_info:
        adapter.fetch_page(request())

    assert exc_info.value.retry_after_seconds is None


def test_rate_limit_error_remains_an_unavailable_error():
    error = HistoricalDataSourceRateLimitError(
        "limited",
        retry_after_seconds=1.0,
    )

    assert isinstance(
        error,
        HistoricalDataSourceUnavailableError,
    )


def test_negative_retry_after_fails_closed():
    with pytest.raises(ValueError):
        HistoricalDataSourceRateLimitError(
            "limited",
            retry_after_seconds=-1,
        )


def test_collector_has_no_normalization_storage_or_trading_authority():
    import python.historical_data_collector as module

    public_names = {
        name.lower()
        for name in module.__all__
    }

    forbidden = (
        "normalize",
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