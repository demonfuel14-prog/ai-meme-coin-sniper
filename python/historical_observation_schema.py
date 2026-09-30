"""
Canonical historical market observation schema.

Phase 7 - Historical Data Pipeline
Step 4 - Canonical Historical Observation Schema

This module defines structure only.

It does NOT:
- collect provider data
- normalize provider responses
- fabricate missing market values
- validate dataset quality
- build dataset fingerprints
- modify Champion or Challenger state
- authorize promotion or rollback
- submit trades
- connect to a wallet

Later Phase 7 steps own those responsibilities.
"""

HISTORICAL_OBSERVATION_SCHEMA_VERSION = "historical_market_observation_v1"
HISTORICAL_OBSERVATION_LAYER = "normalized"


# Stable canonical field order.
#
# Every normalized historical observation will use these names.
# Provider-unavailable market values remain explicit None rather than
# being guessed, synthesized, forward-filled, or otherwise fabricated.
CANONICAL_HISTORICAL_OBSERVATION_FIELDS = (
    "schema_version",

    # Observation identity / time
    "timestamp",
    "chain_id",
    "address",
    "name",
    "symbol",

    # Market / pair identity
    "pair_address",
    "dex_id",
    "quote_token_address",

    # Price
    "price",
    "price_native",

    # Liquidity
    "liquidity_usd",

    # Volume windows
    "volume_5m_usd",
    "volume_1h_usd",
    "volume_6h_usd",
    "volume_24h_usd",

    # Buy / sell activity
    "buys_5m",
    "sells_5m",
    "buys_1h",
    "sells_1h",
    "buys_6h",
    "sells_6h",
    "buys_24h",
    "sells_24h",

    # Explicit transaction totals
    "transactions_5m",
    "transactions_1h",
    "transactions_6h",
    "transactions_24h",

    # Additional market features
    "fdv_usd",
    "market_cap_usd",
    "pair_created_at",

    # Observation-level source provenance
    "source_provider",
    "source_reference",
    "collected_at",
)


# These fields establish what observation this is and where it came from.
# They are structurally required to identify a canonical observation.
REQUIRED_NON_NULL_FIELDS = (
    "schema_version",
    "timestamp",
    "chain_id",
    "address",
    "pair_address",
    "source_provider",
    "collected_at",
)


# Existing backtesting code already expects these names.
# Keeping this explicit prevents Phase 7 from silently breaking the
# current read-only backtesting interface.
BACKTEST_COMPATIBILITY_FIELDS = (
    "timestamp",
    "address",
    "name",
    "symbol",
    "price",
    "liquidity_usd",
    "volume_24h_usd",
    "buys_24h",
    "sells_24h",
)


# Canonical observations preserve missing provider data explicitly.
# Step 10 will later enforce the actual fail-closed quality rules.
NULLABLE_FIELDS = tuple(
    field
    for field in CANONICAL_HISTORICAL_OBSERVATION_FIELDS
    if field not in REQUIRED_NON_NULL_FIELDS
)


TRANSACTION_WINDOWS = (
    "5m",
    "1h",
    "6h",
    "24h",
)


HISTORICAL_OBSERVATION_SCHEMA = {
    "schema_version": HISTORICAL_OBSERVATION_SCHEMA_VERSION,
    "layer": HISTORICAL_OBSERVATION_LAYER,
    "field_order": CANONICAL_HISTORICAL_OBSERVATION_FIELDS,
    "required_non_null_fields": REQUIRED_NON_NULL_FIELDS,
    "nullable_fields": NULLABLE_FIELDS,
    "backtest_compatibility_fields": BACKTEST_COMPATIBILITY_FIELDS,
    "transaction_windows": TRANSACTION_WINDOWS,
    "missing_value_policy": (
        "Provider-unavailable market values remain explicit None; "
        "canonical historical observations must never fabricate them."
    ),
    "timestamp_policy": (
        "timestamp and collected_at represent UTC times; canonical "
        "format enforcement is implemented by later validation steps."
    ),
}


__all__ = [
    "HISTORICAL_OBSERVATION_SCHEMA_VERSION",
    "HISTORICAL_OBSERVATION_LAYER",
    "CANONICAL_HISTORICAL_OBSERVATION_FIELDS",
    "REQUIRED_NON_NULL_FIELDS",
    "BACKTEST_COMPATIBILITY_FIELDS",
    "NULLABLE_FIELDS",
    "TRANSACTION_WINDOWS",
    "HISTORICAL_OBSERVATION_SCHEMA",
]