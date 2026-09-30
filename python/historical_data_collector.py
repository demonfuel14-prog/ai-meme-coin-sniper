"""
Bounded historical data collection orchestration.

Phase 7 - Historical Data Pipeline
Step 7 - Pagination, rate-limit handling, retry/backoff,
         and bounded collection.

Architecture:

    HistoricalDataCollector
        |
        +--> HistoricalDataSourceAdapter.fetch_page()
        |       |
        |       +--> one provider-native page
        |
        +--> retry/backoff
        +--> cursor progression
        +--> page bound
        +--> record bound
        +--> cursor-cycle protection
        |
        v
    bounded raw provider evidence

This module intentionally does NOT:
- normalize provider evidence
- validate canonical market-data quality
- deduplicate canonical observations
- persist datasets
- create dataset identities
- modify strategy parameters
- modify Champion or Challenger state
- connect to a wallet
- submit trades

Those responsibilities remain isolated to later Phase 7 or later phases.
"""

from __future__ import annotations

from dataclasses import dataclass
import time
from typing import Any, Callable, Mapping

from python.historical_data_source import (
    HistoricalDataPage,
    HistoricalDataRequest,
    HistoricalDataSourceAdapter,
    HistoricalDataSourceRateLimitError,
    HistoricalDataSourceUnavailableError,
)


HISTORICAL_DATA_COLLECTOR_VERSION = (
    "historical_data_collector_v1"
)


@dataclass(frozen=True)
class HistoricalCollectionConfig:
    """
    Hard collection and retry bounds.

    All bounds are explicit so a provider cannot cause an unbounded
    pagination or retry loop.
    """

    max_pages: int = 25
    max_records: int = 25_000
    max_retries_per_page: int = 3
    base_backoff_seconds: float = 0.5
    max_backoff_seconds: float = 30.0
    respect_retry_after: bool = True

    def __post_init__(self) -> None:
        if not isinstance(self.max_pages, int) or self.max_pages <= 0:
            raise ValueError(
                "max_pages must be a positive integer"
            )

        if (
            not isinstance(self.max_records, int)
            or self.max_records <= 0
        ):
            raise ValueError(
                "max_records must be a positive integer"
            )

        if (
            not isinstance(self.max_retries_per_page, int)
            or self.max_retries_per_page < 0
        ):
            raise ValueError(
                "max_retries_per_page must be a non-negative integer"
            )

        if self.base_backoff_seconds < 0:
            raise ValueError(
                "base_backoff_seconds must not be negative"
            )

        if self.max_backoff_seconds < self.base_backoff_seconds:
            raise ValueError(
                "max_backoff_seconds must be greater than or equal "
                "to base_backoff_seconds"
            )


@dataclass(frozen=True)
class HistoricalDataCollectionResult:
    """
    Immutable result from one bounded collection operation.

    pages preserve complete raw provider pages for provenance.

    raw_records is the explicitly bounded record view exposed to
    downstream Phase 7 processing.
    """

    request: HistoricalDataRequest
    pages: tuple[HistoricalDataPage, ...]
    raw_records: tuple[Mapping[str, Any], ...]
    stop_reason: str
    total_retries: int
    records_truncated: bool

    @property
    def page_count(self) -> int:
        return len(self.pages)

    @property
    def record_count(self) -> int:
        return len(self.raw_records)


class HistoricalDataCollectionError(RuntimeError):
    """Base collection-orchestration error."""


class HistoricalDataCursorCycleError(HistoricalDataCollectionError):
    """Provider returned a cursor that would create a pagination loop."""


class HistoricalDataCollector:
    """
    Provider-neutral bounded pagination and retry orchestrator.

    The collector never interprets provider-native market fields.
    """

    version = HISTORICAL_DATA_COLLECTOR_VERSION

    def __init__(
        self,
        adapter: HistoricalDataSourceAdapter,
        *,
        config: HistoricalCollectionConfig | None = None,
        sleep: Callable[[float], None] | None = None,
    ) -> None:
        if not isinstance(adapter, HistoricalDataSourceAdapter):
            raise TypeError(
                "adapter must implement HistoricalDataSourceAdapter"
            )

        self._adapter = adapter
        self._config = config or HistoricalCollectionConfig()
        self._sleep = sleep or time.sleep

    @property
    def adapter(self) -> HistoricalDataSourceAdapter:
        return self._adapter

    @property
    def config(self) -> HistoricalCollectionConfig:
        return self._config

    def _retry_delay(
        self,
        retry_number: int,
        retry_after_seconds: float | None = None,
    ) -> float:
        """
        Calculate deterministic exponential backoff.

        retry_number is zero-based:
            first retry  -> base
            second retry -> base * 2
            third retry  -> base * 4

        A numeric provider Retry-After value can increase the delay,
        but can never bypass max_backoff_seconds.
        """

        delay = self._config.base_backoff_seconds * (
            2 ** retry_number
        )

        delay = min(
            delay,
            self._config.max_backoff_seconds,
        )

        if (
            self._config.respect_retry_after
            and retry_after_seconds is not None
        ):
            delay = max(
                delay,
                float(retry_after_seconds),
            )

            delay = min(
                delay,
                self._config.max_backoff_seconds,
            )

        return float(delay)

    def collect(
        self,
        request: HistoricalDataRequest,
    ) -> HistoricalDataCollectionResult:
        if not isinstance(request, HistoricalDataRequest):
            raise TypeError(
                "request must be a HistoricalDataRequest"
            )

        pages: list[HistoricalDataPage] = []
        raw_records: list[Mapping[str, Any]] = []

        cursor: str | None = None
        seen_cursors: set[str] = set()

        total_retries = 0
        retries_for_page = 0
        records_truncated = False

        while True:
            try:
                page = self._adapter.fetch_page(
                    request,
                    cursor=cursor,
                )

            except HistoricalDataSourceRateLimitError as exc:
                if (
                    retries_for_page
                    >= self._config.max_retries_per_page
                ):
                    raise

                delay = self._retry_delay(
                    retries_for_page,
                    exc.retry_after_seconds,
                )

                self._sleep(delay)

                retries_for_page += 1
                total_retries += 1
                continue

            except HistoricalDataSourceUnavailableError:
                if (
                    retries_for_page
                    >= self._config.max_retries_per_page
                ):
                    raise

                delay = self._retry_delay(
                    retries_for_page,
                )

                self._sleep(delay)

                retries_for_page += 1
                total_retries += 1
                continue

            retries_for_page = 0

            if not isinstance(page, HistoricalDataPage):
                raise HistoricalDataCollectionError(
                    "adapter returned a non-HistoricalDataPage value"
                )

            pages.append(page)

            page_records = tuple(page.raw_records)

            remaining_record_capacity = (
                self._config.max_records
                - len(raw_records)
            )

            if len(page_records) >= remaining_record_capacity:
                accepted_records = page_records[
                    :remaining_record_capacity
                ]

                raw_records.extend(accepted_records)

                records_truncated = (
                    len(page_records)
                    > remaining_record_capacity
                )

                stop_reason = "record_limit"
                break

            raw_records.extend(page_records)

            next_cursor = page.next_cursor

            if next_cursor is None:
                stop_reason = "exhausted"
                break

            if (
                next_cursor == cursor
                or next_cursor in seen_cursors
            ):
                raise HistoricalDataCursorCycleError(
                    "Historical provider cursor cycle detected: "
                    f"{next_cursor!r}"
                )

            if cursor is not None:
                seen_cursors.add(cursor)

            cursor = next_cursor

            if len(pages) >= self._config.max_pages:
                stop_reason = "page_limit"
                break

        return HistoricalDataCollectionResult(
            request=request,
            pages=tuple(pages),
            raw_records=tuple(raw_records),
            stop_reason=stop_reason,
            total_retries=total_retries,
            records_truncated=records_truncated,
        )


__all__ = [
    "HISTORICAL_DATA_COLLECTOR_VERSION",
    "HistoricalCollectionConfig",
    "HistoricalDataCollectionResult",
    "HistoricalDataCollectionError",
    "HistoricalDataCursorCycleError",
    "HistoricalDataCollector",
]