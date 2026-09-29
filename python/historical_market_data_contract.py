from __future__ import annotations

from copy import deepcopy
from typing import Any


HISTORICAL_MARKET_DATA_CONTRACT_VERSION = (
    "historical_market_data_contract_v1"
)

RAW_EVIDENCE_SCHEMA_VERSION = (
    "historical_raw_evidence_v1"
)

NORMALIZED_OBSERVATION_SCHEMA_VERSION = (
    "historical_market_observation_v1"
)

HISTORICAL_DATASET_SCHEMA_VERSION = (
    "historical_market_dataset_v1"
)

HISTORICAL_DATASET_CONSUMER_VERSION = (
    "historical_market_dataset_consumer_v1"
)


# Phase 7 is a historical-evidence pipeline only.
# It has no authority over strategy selection, Champion state,
# rollback, promotion, or execution.
HISTORICAL_DATA_PIPELINE_CONTROL_AUTHORITY = False

AUTOMATIC_CHAMPION_PROMOTION_ALLOWED = False
UNATTENDED_PROMOTION_ALLOWED = False
AUTOMATIC_ROLLBACK_ALLOWED = False
REAL_MONEY_EXECUTION_ALLOWED = False

HISTORICAL_DATA_CAN_MUTATE_CHAMPION = False
HISTORICAL_DATA_CAN_SELECT_STRATEGY = False
HISTORICAL_DATA_CAN_EXECUTE_TRADES = False
HISTORICAL_DATA_CAN_REPAIR_SOURCE_EVIDENCE = False


HISTORICAL_DATA_LAYERS = (
    "raw",
    "normalized",
    "dataset",
    "consumer",
)


NORMALIZED_IDENTITY_FIELDS = (
    "schema_version",
    "provider",
    "chain_id",
    "token_address",
    "observed_at",
)


NORMALIZED_OPTIONAL_IDENTITY_FIELDS = (
    "pair_address",
    "token_name",
    "token_symbol",
)


NORMALIZED_MARKET_FEATURE_FIELDS = (
    "price_usd",
    "liquidity_usd",
    "volume_24h_usd",
    "buys_24h",
    "sells_24h",
    "transaction_count_24h",
)


# Compatibility boundary discovered during the Phase 7 Step 2
# source audit. Phase 7 can normalize to canonical names while
# preserving a deterministic mapping for the existing backtest
# feature vocabulary.
LEGACY_BACKTEST_FIELD_MAP = {
    "timestamp": "observed_at",
    "address": "token_address",
    "name": "token_name",
    "symbol": "token_symbol",
    "price": "price_usd",
    "liquidity_usd": "liquidity_usd",
    "volume_24h_usd": "volume_24h_usd",
    "buys_24h": "buys_24h",
    "sells_24h": "sells_24h",
}


MISSING_MARKET_FEATURE_POLICY = (
    "explicit_null_never_fabricate"
)

TIMESTAMP_POLICY = "utc_rfc3339"

ORDERING_POLICY = (
    "observed_at_then_provider_then_chain_then_token_then_pair"
)

DUPLICATE_POLICY = (
    "reject_conflicting_identity_preserve_exact_idempotency"
)

RAW_EVIDENCE_POLICY = (
    "immutable_provider_evidence"
)

NORMALIZATION_POLICY = (
    "deterministic_no_feature_invention"
)

DATASET_POLICY = (
    "deterministic_read_only_evidence"
)

CONSUMER_POLICY = (
    "read_only_no_control_authority"
)


def _build_contract() -> dict[str, Any]:
    return {
        "contract_version": (
            HISTORICAL_MARKET_DATA_CONTRACT_VERSION
        ),
        "layers": {
            "raw": {
                "schema_version": (
                    RAW_EVIDENCE_SCHEMA_VERSION
                ),
                "purpose": (
                    "Preserve provider-native evidence "
                    "and collection provenance."
                ),
                "required_fields": [
                    "schema_version",
                    "provider",
                    "provider_request_id",
                    "request_parameters",
                    "collected_at",
                    "raw_payload_sha256",
                    "payload",
                ],
                "policy": RAW_EVIDENCE_POLICY,
            },
            "normalized": {
                "schema_version": (
                    NORMALIZED_OBSERVATION_SCHEMA_VERSION
                ),
                "purpose": (
                    "Represent canonical market observations "
                    "without inventing missing features."
                ),
                "required_identity_fields": list(
                    NORMALIZED_IDENTITY_FIELDS
                ),
                "optional_identity_fields": list(
                    NORMALIZED_OPTIONAL_IDENTITY_FIELDS
                ),
                "market_feature_fields": list(
                    NORMALIZED_MARKET_FEATURE_FIELDS
                ),
                "missing_feature_policy": (
                    MISSING_MARKET_FEATURE_POLICY
                ),
                "timestamp_policy": (
                    TIMESTAMP_POLICY
                ),
                "normalization_policy": (
                    NORMALIZATION_POLICY
                ),
            },
            "dataset": {
                "schema_version": (
                    HISTORICAL_DATASET_SCHEMA_VERSION
                ),
                "purpose": (
                    "Package deterministic ordered "
                    "observations with provenance and "
                    "integrity metadata."
                ),
                "required_metadata_fields": [
                    "schema_version",
                    "dataset_id",
                    "dataset_fingerprint",
                    "created_at",
                    "source_providers",
                    "observation_schema_version",
                    "observation_count",
                    "time_range",
                    "feature_coverage",
                    "provenance",
                ],
                "ordering_policy": (
                    ORDERING_POLICY
                ),
                "duplicate_policy": (
                    DUPLICATE_POLICY
                ),
                "policy": DATASET_POLICY,
            },
            "consumer": {
                "schema_version": (
                    HISTORICAL_DATASET_CONSUMER_VERSION
                ),
                "purpose": (
                    "Expose historical datasets to "
                    "backtesting as read-only evidence."
                ),
                "policy": CONSUMER_POLICY,
                "can_mutate_source": False,
                "can_mutate_dataset": False,
                "can_mutate_champion": False,
                "can_select_strategy": False,
                "can_execute_trades": False,
            },
        },
        "legacy_backtest_compatibility": dict(
            LEGACY_BACKTEST_FIELD_MAP
        ),
        "safety": {
            "database_or_pipeline_control_authority": (
                HISTORICAL_DATA_PIPELINE_CONTROL_AUTHORITY
            ),
            "automatic_champion_promotion_allowed": (
                AUTOMATIC_CHAMPION_PROMOTION_ALLOWED
            ),
            "unattended_promotion_allowed": (
                UNATTENDED_PROMOTION_ALLOWED
            ),
            "automatic_rollback_allowed": (
                AUTOMATIC_ROLLBACK_ALLOWED
            ),
            "real_money_execution_allowed": (
                REAL_MONEY_EXECUTION_ALLOWED
            ),
            "historical_data_can_mutate_champion": (
                HISTORICAL_DATA_CAN_MUTATE_CHAMPION
            ),
            "historical_data_can_select_strategy": (
                HISTORICAL_DATA_CAN_SELECT_STRATEGY
            ),
            "historical_data_can_execute_trades": (
                HISTORICAL_DATA_CAN_EXECUTE_TRADES
            ),
            "historical_data_can_repair_source_evidence": (
                HISTORICAL_DATA_CAN_REPAIR_SOURCE_EVIDENCE
            ),
        },
    }


_HISTORICAL_MARKET_DATA_CONTRACT = (
    _build_contract()
)


def get_historical_market_data_contract() -> dict[str, Any]:
    """Return an isolated copy of the Phase 7 data contract."""

    return deepcopy(
        _HISTORICAL_MARKET_DATA_CONTRACT
    )


def validate_historical_market_data_contract(
    contract: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate the contract and fail closed on unsafe drift."""

    candidate = (
        get_historical_market_data_contract()
        if contract is None
        else deepcopy(contract)
    )

    if (
        candidate.get("contract_version")
        != HISTORICAL_MARKET_DATA_CONTRACT_VERSION
    ):
        raise ValueError(
            "Unsupported historical market data "
            "contract version."
        )

    layers = candidate.get(
        "layers"
    )

    if (
        not isinstance(layers, dict)
        or tuple(layers)
        != HISTORICAL_DATA_LAYERS
    ):
        raise ValueError(
            "Historical market data layers are "
            "missing, reordered, or unknown."
        )

    expected_versions = {
        "raw": RAW_EVIDENCE_SCHEMA_VERSION,
        "normalized": (
            NORMALIZED_OBSERVATION_SCHEMA_VERSION
        ),
        "dataset": (
            HISTORICAL_DATASET_SCHEMA_VERSION
        ),
        "consumer": (
            HISTORICAL_DATASET_CONSUMER_VERSION
        ),
    }

    for layer, version in expected_versions.items():
        if (
            layers[layer].get(
                "schema_version"
            )
            != version
        ):
            raise ValueError(
                f"Unexpected {layer} schema version."
            )

    normalized = layers[
        "normalized"
    ]

    if tuple(
        normalized.get(
            "required_identity_fields",
            (),
        )
    ) != NORMALIZED_IDENTITY_FIELDS:
        raise ValueError(
            "Normalized identity contract drifted."
        )

    if tuple(
        normalized.get(
            "market_feature_fields",
            (),
        )
    ) != NORMALIZED_MARKET_FEATURE_FIELDS:
        raise ValueError(
            "Normalized market feature "
            "contract drifted."
        )

    if (
        normalized.get(
            "missing_feature_policy"
        )
        != MISSING_MARKET_FEATURE_POLICY
    ):
        raise ValueError(
            "Missing-feature policy must remain "
            "explicit and non-fabricating."
        )

    if (
        normalized.get(
            "timestamp_policy"
        )
        != TIMESTAMP_POLICY
    ):
        raise ValueError(
            "Historical observation timestamps "
            "must remain UTC RFC3339."
        )

    compatibility = candidate.get(
        "legacy_backtest_compatibility"
    )

    if (
        compatibility
        != LEGACY_BACKTEST_FIELD_MAP
    ):
        raise ValueError(
            "Legacy backtest compatibility "
            "mapping drifted."
        )

    safety = candidate.get(
        "safety"
    )

    if (
        not isinstance(safety, dict)
        or not safety
    ):
        raise ValueError(
            "Historical data safety contract "
            "is missing."
        )

    enabled = [
        name
        for name, value
        in safety.items()
        if value is not False
    ]

    if enabled:
        raise ValueError(
            "Historical data contract attempted "
            "to enable control authority: "
            + ", ".join(
                sorted(enabled)
            )
        )

    consumer = layers[
        "consumer"
    ]

    for field in (
        "can_mutate_source",
        "can_mutate_dataset",
        "can_mutate_champion",
        "can_select_strategy",
        "can_execute_trades",
    ):
        if (
            consumer.get(field)
            is not False
        ):
            raise ValueError(
                "Historical data consumer must "
                f"remain read-only: {field}"
            )

    for key in (
        "required_fields",
        "required_identity_fields",
        "optional_identity_fields",
        "market_feature_fields",
        "required_metadata_fields",
    ):
        for layer in layers.values():
            values = layer.get(
                key
            )

            if (
                values is not None
                and len(values)
                != len(set(values))
            ):
                raise ValueError(
                    f"Duplicate field in {key}."
                )

    return candidate
