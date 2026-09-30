"""
GeckoTerminal historical OHLCV ingestion adapter.

Phase 7 - Historical Data Pipeline
Step 6 - First Historical-Data Ingestion Adapter

This adapter retrieves one page of real provider OHLCV evidence.

Provider:
    GeckoTerminal Public API

Endpoint family:
    /networks/{network}/pools/{pool_address}/ohlcv/{timeframe}

Important architecture boundary:

    GeckoTerminal
        |
        v
    GeckoTerminalHistoricalDataSource
        |
        v
    RAW PROVIDER EVIDENCE
        |
        v
    normalization layer (Step 8)
        |
        v
    canonical historical observations

This module intentionally does NOT:
- normalize OHLCV into the canonical Phase 7 schema
- fabricate liquidity or transaction values
- retry requests
- perform rate-limit sleeping/backoff
- collect multiple pages automatically
- deduplicate observations
- persist datasets
- modify Champion or Challenger state
- submit trades
- connect to a wallet

Pagination orchestration, retries, rate-limit handling, bounded
collection, normalization, validation, and storage belong to later
Phase 7 steps.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable, Mapping
from urllib.parse import quote, urlencode

import requests

from python.historical_data_source import (
    HistoricalDataPage,
    HistoricalDataRequest,
    HistoricalDataSourceAdapter,
    HistoricalDataSourceRateLimitError,
    HistoricalDataSourceResponseError,
    HistoricalDataSourceUnavailableError,
)


GECKOTERMINAL_PROVIDER_NAME = "geckoterminal"
GECKOTERMINAL_ADAPTER_VERSION = "geckoterminal_ohlcv_v1"

GECKOTERMINAL_BASE_URL = "https://api.geckoterminal.com/api/v2"
GECKOTERMINAL_API_VERSION = "20230203"

GECKOTERMINAL_DEFAULT_TIMEFRAME = "minute"
GECKOTERMINAL_DEFAULT_AGGREGATE = 1
GECKOTERMINAL_DEFAULT_LIMIT = 1000
GECKOTERMINAL_DEFAULT_CURRENCY = "usd"
GECKOTERMINAL_DEFAULT_TIMEOUT_SECONDS = 15.0


def _parse_utc_timestamp(value: str, field_name: str) -> int:
    """
    Parse an offset-aware ISO-8601 timestamp into Unix seconds.

    Naive timestamps fail closed because Phase 7 requires unambiguous
    historical time boundaries.
    """

    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty ISO-8601 timestamp")

    normalized = value.strip()

    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"

    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValueError(
            f"{field_name} must be a valid ISO-8601 timestamp"
        ) from exc

    if parsed.tzinfo is None:
        raise ValueError(
            f"{field_name} must include an explicit UTC offset or Z suffix"
        )

    return int(parsed.astimezone(timezone.utc).timestamp())


def _cursor_to_epoch(cursor: str) -> int:
    try:
        value = int(cursor)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            "GeckoTerminal cursor must be a Unix timestamp string"
        ) from exc

    if value <= 0:
        raise ValueError(
            "GeckoTerminal cursor must be a positive Unix timestamp"
        )

    return value


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _format_utc_timestamp(value: datetime) -> str:
    if value.tzinfo is None:
        raise ValueError("collection clock must return timezone-aware datetime")

    utc_value = value.astimezone(timezone.utc)

    return utc_value.isoformat().replace("+00:00", "Z")


class GeckoTerminalHistoricalDataSource(HistoricalDataSourceAdapter):
    """
    Provider adapter for GeckoTerminal pool OHLCV history.

    One fetch_page call performs exactly one HTTP request.

    Multi-page collection, retry/backoff, rate-limit handling, and
    collection bounds are intentionally deferred to Step 7.
    """

    def __init__(
        self,
        *,
        http_get: Callable[..., Any] | None = None,
        clock: Callable[[], datetime] | None = None,
        timeout_seconds: float = GECKOTERMINAL_DEFAULT_TIMEOUT_SECONDS,
        timeframe: str = GECKOTERMINAL_DEFAULT_TIMEFRAME,
        aggregate: int = GECKOTERMINAL_DEFAULT_AGGREGATE,
        limit: int = GECKOTERMINAL_DEFAULT_LIMIT,
    ) -> None:
        self._http_get = http_get or requests.get
        self._clock = clock or _utc_now

        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be greater than zero")

        if timeframe not in {"minute", "hour", "day"}:
            raise ValueError(
                "timeframe must be one of: minute, hour, day"
            )

        if not isinstance(aggregate, int) or aggregate <= 0:
            raise ValueError("aggregate must be a positive integer")

        if not isinstance(limit, int) or not 1 <= limit <= 1000:
            raise ValueError("limit must be between 1 and 1000")

        self._timeout_seconds = float(timeout_seconds)
        self._timeframe = timeframe
        self._aggregate = aggregate
        self._limit = limit

    @property
    def provider_name(self) -> str:
        return GECKOTERMINAL_PROVIDER_NAME

    @property
    def adapter_version(self) -> str:
        return GECKOTERMINAL_ADAPTER_VERSION

    def fetch_page(
        self,
        request: HistoricalDataRequest,
        cursor: str | None = None,
    ) -> HistoricalDataPage:
        if not isinstance(request, HistoricalDataRequest):
            raise TypeError(
                "request must be a HistoricalDataRequest"
            )

        chain_id = request.chain_id.strip()
        token_address = request.token_address.strip()

        if not chain_id:
            raise ValueError("request.chain_id must not be empty")

        if not token_address:
            raise ValueError("request.token_address must not be empty")

        if not request.pair_address:
            raise ValueError(
                "GeckoTerminal OHLCV ingestion requires pair_address"
            )

        pair_address = request.pair_address.strip()

        if not pair_address:
            raise ValueError(
                "GeckoTerminal OHLCV ingestion requires non-empty pair_address"
            )

        start_epoch = None
        end_epoch = None

        if request.start_timestamp is not None:
            start_epoch = _parse_utc_timestamp(
                request.start_timestamp,
                "start_timestamp",
            )

        if request.end_timestamp is not None:
            end_epoch = _parse_utc_timestamp(
                request.end_timestamp,
                "end_timestamp",
            )

        if (
            start_epoch is not None
            and end_epoch is not None
            and start_epoch >= end_epoch
        ):
            raise ValueError(
                "start_timestamp must be earlier than end_timestamp"
            )

        before_timestamp = None

        if cursor is not None:
            before_timestamp = _cursor_to_epoch(cursor)
        elif end_epoch is not None:
            before_timestamp = end_epoch

        safe_chain = quote(chain_id, safe="")
        safe_pair = quote(pair_address, safe="")

        url = (
            f"{GECKOTERMINAL_BASE_URL}"
            f"/networks/{safe_chain}"
            f"/pools/{safe_pair}"
            f"/ohlcv/{self._timeframe}"
        )

        params: dict[str, Any] = {
            "aggregate": self._aggregate,
            "limit": self._limit,
            "currency": GECKOTERMINAL_DEFAULT_CURRENCY,
            "token": token_address,
        }

        if before_timestamp is not None:
            params["before_timestamp"] = before_timestamp

        headers = {
            "Accept": (
                "application/json;"
                f"version={GECKOTERMINAL_API_VERSION}"
            )
        }

        source_reference = f"{url}?{urlencode(params)}"

        try:
            response = self._http_get(
                url,
                params=params,
                headers=headers,
                timeout=self._timeout_seconds,
            )
        except requests.RequestException as exc:
            raise HistoricalDataSourceUnavailableError(
                f"GeckoTerminal request failed: {exc}"
            ) from exc

        status_code = getattr(response, "status_code", None)

        if status_code == 429:
            retry_after_seconds = None
            response_headers = getattr(response, "headers", None)

            if isinstance(response_headers, Mapping):
                raw_retry_after = response_headers.get("Retry-After")

                if raw_retry_after is not None:
                    try:
                        parsed_retry_after = float(raw_retry_after)
                    except (TypeError, ValueError):
                        parsed_retry_after = None

                    if (
                        parsed_retry_after is not None
                        and parsed_retry_after >= 0
                    ):
                        retry_after_seconds = parsed_retry_after

            raise HistoricalDataSourceRateLimitError(
                "GeckoTerminal rate limited the request; HTTP 429",
                retry_after_seconds=retry_after_seconds,
            )

        if (
            isinstance(status_code, int)
            and 500 <= status_code <= 599
        ):
            raise HistoricalDataSourceUnavailableError(
                f"GeckoTerminal unavailable; HTTP {status_code}"
            )

        if status_code != 200:
            raise HistoricalDataSourceResponseError(
                f"GeckoTerminal returned HTTP {status_code}"
            )

        try:
            payload = response.json()
        except (TypeError, ValueError) as exc:
            raise HistoricalDataSourceResponseError(
                "GeckoTerminal returned invalid JSON"
            ) from exc

        if not isinstance(payload, Mapping):
            raise HistoricalDataSourceResponseError(
                "GeckoTerminal response must be a JSON object"
            )

        data = payload.get("data")

        if not isinstance(data, Mapping):
            raise HistoricalDataSourceResponseError(
                "GeckoTerminal response is missing data object"
            )

        attributes = data.get("attributes")

        if not isinstance(attributes, Mapping):
            raise HistoricalDataSourceResponseError(
                "GeckoTerminal response is missing data.attributes"
            )

        ohlcv_list = attributes.get("ohlcv_list")

        if not isinstance(ohlcv_list, list):
            raise HistoricalDataSourceResponseError(
                "GeckoTerminal response is missing OHLCV list"
            )

        raw_records: list[Mapping[str, Any]] = []
        timestamps: list[int] = []

        for index, row in enumerate(ohlcv_list):
            if not isinstance(row, (list, tuple)):
                raise HistoricalDataSourceResponseError(
                    f"OHLCV row {index} is not an array"
                )

            if len(row) < 6:
                raise HistoricalDataSourceResponseError(
                    f"OHLCV row {index} has fewer than six fields"
                )

            raw_timestamp = row[0]

            if isinstance(raw_timestamp, bool):
                raise HistoricalDataSourceResponseError(
                    f"OHLCV row {index} has invalid timestamp"
                )

            try:
                row_timestamp = int(raw_timestamp)
            except (TypeError, ValueError) as exc:
                raise HistoricalDataSourceResponseError(
                    f"OHLCV row {index} has invalid timestamp"
                ) from exc

            if row_timestamp <= 0:
                raise HistoricalDataSourceResponseError(
                    f"OHLCV row {index} has invalid timestamp"
                )

            timestamps.append(row_timestamp)

            # The provider-native OHLCV array itself is deliberately
            # preserved untouched inside a minimal record envelope.
            raw_records.append(
                {
                    "ohlcv": row,
                }
            )

        next_cursor = None

        if timestamps:
            oldest_timestamp = min(timestamps)

            # The adapter exposes a provider cursor but does not follow it.
            # Step 7 owns the actual pagination loop and collection bounds.
            if start_epoch is None or oldest_timestamp > start_epoch:
                candidate = oldest_timestamp - 1

                if candidate > 0:
                    next_cursor = str(candidate)

        collected_at = _format_utc_timestamp(self._clock())

        raw_page_metadata = {
            "provider_payload_id": data.get("id"),
            "provider_payload_type": data.get("type"),
            "provider_meta": payload.get("meta"),
            "provider_ohlcv_path": "data.attributes.ohlcv_list",
            "timeframe": self._timeframe,
            "aggregate": self._aggregate,
            "currency": GECKOTERMINAL_DEFAULT_CURRENCY,
            "limit": self._limit,
            "requested_token_address": token_address,
            "requested_pair_address": pair_address,
            "requested_start_timestamp": request.start_timestamp,
            "requested_end_timestamp": request.end_timestamp,
            "request_before_timestamp": before_timestamp,
        }

        return HistoricalDataPage(
            provider_name=self.provider_name,
            adapter_version=self.adapter_version,
            request=request,
            collected_at=collected_at,
            raw_records=tuple(raw_records),
            next_cursor=next_cursor,
            source_reference=source_reference,
            raw_page_metadata=raw_page_metadata,
        )


__all__ = [
    "GECKOTERMINAL_PROVIDER_NAME",
    "GECKOTERMINAL_ADAPTER_VERSION",
    "GECKOTERMINAL_BASE_URL",
    "GECKOTERMINAL_API_VERSION",
    "GECKOTERMINAL_DEFAULT_TIMEFRAME",
    "GECKOTERMINAL_DEFAULT_AGGREGATE",
    "GECKOTERMINAL_DEFAULT_LIMIT",
    "GECKOTERMINAL_DEFAULT_CURRENCY",
    "GECKOTERMINAL_DEFAULT_TIMEOUT_SECONDS",
    "GeckoTerminalHistoricalDataSource",
]