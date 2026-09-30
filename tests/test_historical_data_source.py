from dataclasses import FrozenInstanceError
import inspect

import pytest

import python.historical_data_source as data_source_module
from python.historical_data_source import (
    HISTORICAL_DATA_SOURCE_INTERFACE_VERSION,
    HistoricalDataPage,
    HistoricalDataRequest,
    HistoricalDataSourceAdapter,
    HistoricalDataSourceError,
    HistoricalDataSourceResponseError,
    HistoricalDataSourceUnavailableError,
)


def test_interface_is_explicitly_versioned():
    assert (
        HISTORICAL_DATA_SOURCE_INTERFACE_VERSION
        == "historical_data_source_adapter_v1"
    )

    assert (
        HistoricalDataSourceAdapter.interface_version
        == HISTORICAL_DATA_SOURCE_INTERFACE_VERSION
    )


def test_request_represents_provider_neutral_identity_and_time_window():
    request = HistoricalDataRequest(
        chain_id="solana",
        token_address="token-123",
        pair_address="pair-456",
        start_timestamp="2026-01-01T00:00:00Z",
        end_timestamp="2026-01-02T00:00:00Z",
    )

    assert request.chain_id == "solana"
    assert request.token_address == "token-123"
    assert request.pair_address == "pair-456"
    assert request.start_timestamp == "2026-01-01T00:00:00Z"
    assert request.end_timestamp == "2026-01-02T00:00:00Z"


def test_request_is_immutable():
    request = HistoricalDataRequest(
        chain_id="solana",
        token_address="token-123",
    )

    with pytest.raises(FrozenInstanceError):
        request.token_address = "changed"


def test_page_preserves_raw_provider_evidence():
    request = HistoricalDataRequest(
        chain_id="solana",
        token_address="token-123",
    )

    raw_record = {
        "providerPriceField": "1.25",
        "providerVolumeField": "5000",
        "providerSpecificValue": "untouched",
    }

    page = HistoricalDataPage(
        provider_name="dummy-provider",
        adapter_version="dummy-v1",
        request=request,
        collected_at="2026-01-03T00:00:00Z",
        raw_records=(raw_record,),
        source_reference="provider-reference-1",
        raw_page_metadata={
            "providerPage": 7,
        },
    )

    assert page.raw_records == (raw_record,)
    assert page.raw_records[0]["providerSpecificValue"] == "untouched"
    assert page.raw_page_metadata == {"providerPage": 7}


def test_page_supports_opaque_pagination_cursor_without_interpreting_it():
    request = HistoricalDataRequest(
        chain_id="solana",
        token_address="token-123",
    )

    page = HistoricalDataPage(
        provider_name="dummy-provider",
        adapter_version="dummy-v1",
        request=request,
        collected_at="2026-01-03T00:00:00Z",
        raw_records=(),
        next_cursor="opaque-provider-cursor",
    )

    assert page.next_cursor == "opaque-provider-cursor"


def test_page_is_immutable_at_interface_level():
    request = HistoricalDataRequest(
        chain_id="solana",
        token_address="token-123",
    )

    page = HistoricalDataPage(
        provider_name="dummy-provider",
        adapter_version="dummy-v1",
        request=request,
        collected_at="2026-01-03T00:00:00Z",
        raw_records=(),
    )

    with pytest.raises(FrozenInstanceError):
        page.provider_name = "changed"


def test_base_adapter_cannot_be_instantiated_directly():
    with pytest.raises(TypeError):
        HistoricalDataSourceAdapter()


def test_concrete_provider_can_implement_interface_without_pipeline_changes():
    class DummyHistoricalSource(HistoricalDataSourceAdapter):
        @property
        def provider_name(self):
            return "dummy-provider"

        @property
        def adapter_version(self):
            return "dummy-v1"

        def fetch_page(self, request, cursor=None):
            return HistoricalDataPage(
                provider_name=self.provider_name,
                adapter_version=self.adapter_version,
                request=request,
                collected_at="2026-01-03T00:00:00Z",
                raw_records=(
                    {
                        "native_price": "1.00",
                        "native_cursor_seen": cursor,
                    },
                ),
                next_cursor="next-provider-cursor",
            )

    adapter = DummyHistoricalSource()

    request = HistoricalDataRequest(
        chain_id="solana",
        token_address="token-123",
    )

    page = adapter.fetch_page(
        request,
        cursor="current-provider-cursor",
    )

    assert adapter.provider_name == "dummy-provider"
    assert adapter.adapter_version == "dummy-v1"
    assert page.provider_name == "dummy-provider"
    assert page.request == request
    assert page.raw_records[0]["native_price"] == "1.00"
    assert (
        page.raw_records[0]["native_cursor_seen"]
        == "current-provider-cursor"
    )
    assert page.next_cursor == "next-provider-cursor"


def test_standardized_error_hierarchy_exists():
    assert issubclass(
        HistoricalDataSourceUnavailableError,
        HistoricalDataSourceError,
    )

    assert issubclass(
        HistoricalDataSourceResponseError,
        HistoricalDataSourceError,
    )

    assert issubclass(
        HistoricalDataSourceError,
        RuntimeError,
    )


def test_adapter_module_does_not_depend_on_specific_provider():
    source = inspect.getsource(data_source_module).lower()

    forbidden_provider_dependencies = (
        "dexscreener",
        "meme_coin_scanner",
        "requests.get",
        "requests.post",
        "api.dex",
        "http://",
        "https://",
    )

    for forbidden in forbidden_provider_dependencies:
        assert forbidden not in source


def test_adapter_boundary_does_not_perform_normalization():
    source = inspect.getsource(data_source_module)

    assert "historical_observation_schema" not in source
    assert "CANONICAL_HISTORICAL_OBSERVATION_FIELDS" not in source


def test_public_interface_has_zero_trading_or_champion_authority():
    public_names = {
        name.lower()
        for name in data_source_module.__all__
    }

    forbidden_authority = (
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
        for forbidden in forbidden_authority:
            assert forbidden not in name