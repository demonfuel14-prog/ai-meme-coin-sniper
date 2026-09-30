"""
Provider-neutral historical market-data source boundary.

Phase 7 - Historical Data Pipeline
Step 5 - Historical Data-Source Adapter Interface

Architecture:

    PROVIDER
       |
       v
    HistoricalDataSourceAdapter
       |
       v
    RAW PROVIDER EVIDENCE
       |
       v
    normalization layer (later Phase 7 step)
       |
       v
    canonical historical observations

This module intentionally defines only the provider boundary.

It does NOT:
- implement a specific market-data provider
- perform network requests itself
- normalize provider records
- fabricate missing values
- persist datasets
- deduplicate observations
- retry failed requests
- enforce rate limits
- select strategy parameters
- modify Champion or Challenger state
- connect to a wallet
- execute trades

Those responsibilities belong to other protected Phase 7 or later phases.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Mapping


HISTORICAL_DATA_SOURCE_INTERFACE_VERSION = (
    "historical_data_source_adapter_v1"
)


@dataclass(frozen=True)
class HistoricalDataRequest:
    """
    Provider-neutral description of historical evidence being requested.

    Timestamps, when supplied, represent UTC boundaries.

    This object intentionally does not contain provider-specific URL,
    authentication, pagination, retry, or rate-limit configuration.
    """

    chain_id: str
    token_address: str
    pair_address: str | None = None
    start_timestamp: str | None = None
    end_timestamp: str | None = None


@dataclass(frozen=True)
class HistoricalDataPage:
    """
    One provider-native page of historical evidence.

    raw_records must remain provider-native at this boundary.

    No field in raw_records is renamed, synthesized, forward-filled,
    normalized, or otherwise converted into the canonical observation
    schema here.

    raw_page_metadata preserves provider-native page/envelope evidence
    when an adapter needs to retain it.

    next_cursor is opaque to the pipeline. The provider adapter owns its
    interpretation. Step 7 will implement bounded pagination behavior.
    """

    provider_name: str
    adapter_version: str
    request: HistoricalDataRequest
    collected_at: str
    raw_records: tuple[Mapping[str, Any], ...]
    next_cursor: str | None = None
    source_reference: str | None = None
    raw_page_metadata: Mapping[str, Any] | None = None


class HistoricalDataSourceError(RuntimeError):
    """Base error raised by historical data-source adapters."""


class HistoricalDataSourceUnavailableError(HistoricalDataSourceError):
    """The provider could not be reached or was unavailable."""


class HistoricalDataSourceRateLimitError(
    HistoricalDataSourceUnavailableError
):
    """
    Provider rate-limit response.

    retry_after_seconds is optional provider evidence. Collection
    orchestration may honor it while still enforcing its own hard
    maximum backoff bound.
    """

    def __init__(
        self,
        message: str,
        *,
        retry_after_seconds: float | None = None,
    ) -> None:
        super().__init__(message)

        if retry_after_seconds is not None:
            retry_after_seconds = float(retry_after_seconds)

            if retry_after_seconds < 0:
                raise ValueError(
                    "retry_after_seconds must not be negative"
                )

        self.retry_after_seconds = retry_after_seconds


class HistoricalDataSourceResponseError(HistoricalDataSourceError):
    """The provider returned an unusable or invalid response."""


class HistoricalDataSourceAdapter(ABC):
    """
    Abstract provider-neutral historical-data adapter.

    Concrete provider implementations belong behind this interface.

    The interface returns raw provider evidence only. It has no
    normalization, dataset-storage, strategy, Champion, wallet, or
    execution authority.
    """

    interface_version = HISTORICAL_DATA_SOURCE_INTERFACE_VERSION

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Stable provider identifier."""
        raise NotImplementedError

    @property
    @abstractmethod
    def adapter_version(self) -> str:
        """Version of the concrete provider adapter."""
        raise NotImplementedError

    @abstractmethod
    def fetch_page(
        self,
        request: HistoricalDataRequest,
        cursor: str | None = None,
    ) -> HistoricalDataPage:
        """
        Fetch one provider-native page of historical evidence.

        cursor is intentionally opaque and provider-controlled.

        Implementations must return raw provider evidence. They must not
        convert records into the canonical normalized observation schema.
        """
        raise NotImplementedError


__all__ = [
    "HISTORICAL_DATA_SOURCE_INTERFACE_VERSION",
    "HistoricalDataRequest",
    "HistoricalDataPage",
    "HistoricalDataSourceError",
    "HistoricalDataSourceUnavailableError",
    "HistoricalDataSourceRateLimitError",
    "HistoricalDataSourceResponseError",
    "HistoricalDataSourceAdapter",
]