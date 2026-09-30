"""
Historical provider-data normalization.

Phase 7 - Historical Data Pipeline
Step 8 - Normalization Layer

Architecture:

    RAW provider evidence
        |
        v
    HistoricalDataNormalizer
        |
        v
    historical_market_observation_v1

This module converts provider-native GeckoTerminal OHLCV evidence into
the canonical Phase 7 historical observation schema.

Critical rules:

- Raw provider evidence remains separate and unchanged.
- Only values legitimately derivable from provider evidence are mapped.
- Missing canonical values remain explicit None.
- OHLCV candle volume is NOT falsely relabeled as rolling 5m/1h/6h/24h
  volume.
- Buy/sell counts are NOT invented.
- Transaction counts are NOT invented.
- Liquidity is NOT invented.
- FDV / market cap are NOT invented.
- No sorting is performed here.
- No deduplication is performed here.
- No dataset persistence occurs here.
- No Champion, Challenger, wallet, or trading authority exists here.

Timestamp/order validation and duplicate protection belong to Step 9.
Quality validation belongs to Step 10.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
import math
from typing import Any

from python.geckoterminal_historical_data_source import (
    GECKOTERMINAL_ADAPTER_VERSION,
    GECKOTERMINAL_PROVIDER_NAME,
)
from python.historical_data_collector import (
    HistoricalDataCollectionResult,
)
from python.historical_observation_schema import (
    CANONICAL_HISTORICAL_OBSERVATION_FIELDS,
    HISTORICAL_OBSERVATION_SCHEMA_VERSION,
)


HISTORICAL_DATA_NORMALIZER_VERSION = (
    "historical_data_normalizer_v1"
)


class HistoricalDataNormalizationError(ValueError):
    """Provider evidence cannot be safely normalized."""


@dataclass(frozen=True)
class HistoricalNormalizationResult:
    """
    Immutable normalized result.

    observations preserve provider collection order exactly.

    Step 8 intentionally does not sort or deduplicate them.
    """

    normalizer_version: str
    source_provider: str
    source_adapter_version: str
    observations: tuple[Mapping[str, Any], ...]
    input_page_count: int
    input_record_count: int

    @property
    def observation_count(self) -> int:
        return len(self.observations)


def _utc_iso_from_epoch(value: Any) -> str:
    if isinstance(value, bool):
        raise HistoricalDataNormalizationError(
            "OHLCV timestamp must be a Unix timestamp"
        )

    try:
        epoch = int(value)
    except (TypeError, ValueError) as exc:
        raise HistoricalDataNormalizationError(
            "OHLCV timestamp must be a Unix timestamp"
        ) from exc

    if epoch <= 0:
        raise HistoricalDataNormalizationError(
            "OHLCV timestamp must be positive"
        )

    try:
        timestamp = datetime.fromtimestamp(
            epoch,
            tz=timezone.utc,
        )
    except (OverflowError, OSError, ValueError) as exc:
        raise HistoricalDataNormalizationError(
            "OHLCV timestamp is outside supported range"
        ) from exc

    return timestamp.isoformat().replace(
        "+00:00",
        "Z",
    )


def _optional_finite_number(
    value: Any,
    *,
    field_name: str,
) -> float | None:
    """
    Normalize a provider numeric value without inventing one.

    None remains None.

    Positivity and market-quality rules intentionally belong to
    Step 10 rather than normalization.
    """

    if value is None:
        return None

    if isinstance(value, bool):
        raise HistoricalDataNormalizationError(
            f"{field_name} must be numeric or None"
        )

    try:
        normalized = float(value)
    except (TypeError, ValueError) as exc:
        raise HistoricalDataNormalizationError(
            f"{field_name} must be numeric or None"
        ) from exc

    if not math.isfinite(normalized):
        raise HistoricalDataNormalizationError(
            f"{field_name} must be finite"
        )

    return normalized


def _optional_text(value: Any) -> str | None:
    if value is None:
        return None

    if not isinstance(value, str):
        return None

    stripped = value.strip()

    return stripped or None


def _provider_token_metadata(
    page_metadata: Mapping[str, Any] | None,
    requested_token_address: str,
) -> tuple[Mapping[str, Any], Mapping[str, Any]]:
    """
    Return metadata for the requested token and its counterpart.

    GeckoTerminal OHLCV metadata exposes base and quote token metadata.
    The requested token may be either side of the pool.
    """

    if not isinstance(page_metadata, Mapping):
        return {}, {}

    provider_meta = page_metadata.get("provider_meta")

    if not isinstance(provider_meta, Mapping):
        return {}, {}

    base = provider_meta.get("base")
    quote = provider_meta.get("quote")

    if not isinstance(base, Mapping):
        base = {}

    if not isinstance(quote, Mapping):
        quote = {}

    base_address = _optional_text(base.get("address"))
    quote_address = _optional_text(quote.get("address"))

    if base_address == requested_token_address:
        return base, quote

    if quote_address == requested_token_address:
        return quote, base

    # Metadata absence/mismatch does not justify inventing identity
    # details. Required token identity still comes from the original
    # HistoricalDataRequest.
    return {}, {}


def _empty_canonical_observation() -> dict[str, Any]:
    """
    Build every canonical field in its stable declared order.

    All fields begin as explicit None and are populated only when
    legitimately supported.
    """

    return {
        field: None
        for field in CANONICAL_HISTORICAL_OBSERVATION_FIELDS
    }


class GeckoTerminalHistoricalNormalizer:
    """
    Normalize collected GeckoTerminal OHLCV evidence.

    One raw OHLCV candle produces one canonical observation.

    GeckoTerminal OHLCV row layout:
        timestamp, open, high, low, close, volume

    The canonical v1 observation schema has one price field, so the
    candle close is used as the observation price.

    The raw candle volume is deliberately NOT copied into any canonical
    rolling-volume field because a single candle volume is not
    semantically equivalent to volume_5m_usd, volume_1h_usd,
    volume_6h_usd, or volume_24h_usd unless that window has actually
    been derived from sufficient evidence.
    """

    version = HISTORICAL_DATA_NORMALIZER_VERSION

    def normalize(
        self,
        collection: HistoricalDataCollectionResult,
    ) -> HistoricalNormalizationResult:
        if not isinstance(
            collection,
            HistoricalDataCollectionResult,
        ):
            raise TypeError(
                "collection must be HistoricalDataCollectionResult"
            )

        request = collection.request

        chain_id = _optional_text(request.chain_id)
        token_address = _optional_text(request.token_address)
        pair_address = _optional_text(request.pair_address)

        if chain_id is None:
            raise HistoricalDataNormalizationError(
                "chain_id is required for canonical normalization"
            )

        if token_address is None:
            raise HistoricalDataNormalizationError(
                "token_address is required for canonical normalization"
            )

        if pair_address is None:
            raise HistoricalDataNormalizationError(
                "pair_address is required for canonical normalization"
            )

        expected_raw_records = tuple(collection.raw_records)

        normalized: list[Mapping[str, Any]] = []
        raw_index = 0

        for page in collection.pages:
            if page.provider_name != GECKOTERMINAL_PROVIDER_NAME:
                raise HistoricalDataNormalizationError(
                    "GeckoTerminal normalizer received evidence "
                    f"from provider {page.provider_name!r}"
                )

            if page.adapter_version != GECKOTERMINAL_ADAPTER_VERSION:
                raise HistoricalDataNormalizationError(
                    "Unsupported GeckoTerminal adapter version: "
                    f"{page.adapter_version!r}"
                )

            if page.request != request:
                raise HistoricalDataNormalizationError(
                    "Historical page request does not match "
                    "collection request"
                )

            collected_at = _optional_text(page.collected_at)

            if collected_at is None:
                raise HistoricalDataNormalizationError(
                    "collected_at is required for canonical normalization"
                )

            source_reference = _optional_text(
                page.source_reference
            )

            token_meta, counterpart_meta = (
                _provider_token_metadata(
                    page.raw_page_metadata,
                    token_address,
                )
            )

            token_name = _optional_text(
                token_meta.get("name")
            )

            token_symbol = _optional_text(
                token_meta.get("symbol")
            )

            quote_token_address = _optional_text(
                counterpart_meta.get("address")
            )

            for raw_record in page.raw_records:
                # Step 7 may retain a complete final provider page for
                # provenance while exposing only the bounded prefix in
                # collection.raw_records. Never normalize beyond that
                # explicit collection bound.
                if raw_index >= len(expected_raw_records):
                    break

                expected_raw = expected_raw_records[raw_index]

                if raw_record != expected_raw:
                    raise HistoricalDataNormalizationError(
                        "Collection raw-record sequence does not match "
                        "the preserved provider-page sequence"
                    )

                if not isinstance(raw_record, Mapping):
                    raise HistoricalDataNormalizationError(
                        "Raw provider record must be a mapping"
                    )

                row = raw_record.get("ohlcv")

                if not isinstance(row, (list, tuple)):
                    raise HistoricalDataNormalizationError(
                        "GeckoTerminal raw record is missing OHLCV row"
                    )

                if len(row) < 6:
                    raise HistoricalDataNormalizationError(
                        "GeckoTerminal OHLCV row has fewer than "
                        "six fields"
                    )

                observation = _empty_canonical_observation()

                observation["schema_version"] = (
                    HISTORICAL_OBSERVATION_SCHEMA_VERSION
                )

                observation["timestamp"] = (
                    _utc_iso_from_epoch(row[0])
                )

                observation["chain_id"] = chain_id
                observation["address"] = token_address
                observation["name"] = token_name
                observation["symbol"] = token_symbol
                observation["pair_address"] = pair_address

                # OHLCV evidence does not expose a trustworthy DEX ID
                # in the Step 6 raw contract.
                observation["dex_id"] = None

                observation["quote_token_address"] = (
                    quote_token_address
                )

                # Canonical observation price = OHLCV close.
                observation["price"] = (
                    _optional_finite_number(
                        row[4],
                        field_name="OHLCV close price",
                    )
                )

                # The provider evidence used here does not establish
                # native-token price.
                observation["price_native"] = None

                # Do not fabricate or semantically relabel unavailable
                # market features.
                observation["liquidity_usd"] = None

                observation["volume_5m_usd"] = None
                observation["volume_1h_usd"] = None
                observation["volume_6h_usd"] = None
                observation["volume_24h_usd"] = None

                observation["buys_5m"] = None
                observation["sells_5m"] = None
                observation["buys_1h"] = None
                observation["sells_1h"] = None
                observation["buys_6h"] = None
                observation["sells_6h"] = None
                observation["buys_24h"] = None
                observation["sells_24h"] = None

                observation["transactions_5m"] = None
                observation["transactions_1h"] = None
                observation["transactions_6h"] = None
                observation["transactions_24h"] = None

                observation["fdv_usd"] = None
                observation["market_cap_usd"] = None
                observation["pair_created_at"] = None

                observation["source_provider"] = (
                    page.provider_name
                )

                observation["source_reference"] = (
                    source_reference
                )

                observation["collected_at"] = collected_at

                if tuple(observation.keys()) != (
                    CANONICAL_HISTORICAL_OBSERVATION_FIELDS
                ):
                    raise HistoricalDataNormalizationError(
                        "Canonical observation field order drift detected"
                    )

                normalized.append(observation)
                raw_index += 1

        if raw_index != len(expected_raw_records):
            raise HistoricalDataNormalizationError(
                "Not all bounded collection records could be matched "
                "to preserved provider-page evidence"
            )

        return HistoricalNormalizationResult(
            normalizer_version=self.version,
            source_provider=GECKOTERMINAL_PROVIDER_NAME,
            source_adapter_version=GECKOTERMINAL_ADAPTER_VERSION,
            observations=tuple(normalized),
            input_page_count=collection.page_count,
            input_record_count=collection.record_count,
        )


__all__ = [
    "HISTORICAL_DATA_NORMALIZER_VERSION",
    "HistoricalDataNormalizationError",
    "HistoricalNormalizationResult",
    "GeckoTerminalHistoricalNormalizer",
]