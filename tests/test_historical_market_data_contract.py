from __future__ import annotations

import pytest

from python.historical_market_data_contract import (
    AUTOMATIC_CHAMPION_PROMOTION_ALLOWED,
    AUTOMATIC_ROLLBACK_ALLOWED,
    HISTORICAL_DATA_CAN_EXECUTE_TRADES,
    HISTORICAL_DATA_CAN_MUTATE_CHAMPION,
    HISTORICAL_DATA_CAN_REPAIR_SOURCE_EVIDENCE,
    HISTORICAL_DATA_CAN_SELECT_STRATEGY,
    HISTORICAL_DATA_LAYERS,
    HISTORICAL_DATA_PIPELINE_CONTROL_AUTHORITY,
    HISTORICAL_MARKET_DATA_CONTRACT_VERSION,
    LEGACY_BACKTEST_FIELD_MAP,
    MISSING_MARKET_FEATURE_POLICY,
    NORMALIZED_MARKET_FEATURE_FIELDS,
    REAL_MONEY_EXECUTION_ALLOWED,
    TIMESTAMP_POLICY,
    UNATTENDED_PROMOTION_ALLOWED,
    get_historical_market_data_contract,
    validate_historical_market_data_contract,
)


def test_contract_validates_and_is_versioned():
    contract = (
        validate_historical_market_data_contract()
    )

    assert (
        contract["contract_version"]
        == HISTORICAL_MARKET_DATA_CONTRACT_VERSION
    )

    assert (
        tuple(contract["layers"])
        == HISTORICAL_DATA_LAYERS
    )


def test_contract_has_four_explicit_layers():
    contract = (
        get_historical_market_data_contract()
    )

    assert tuple(
        contract["layers"]
    ) == (
        "raw",
        "normalized",
        "dataset",
        "consumer",
    )

    assert (
        contract["layers"]["raw"]["policy"]
        == "immutable_provider_evidence"
    )

    assert (
        contract["layers"]["dataset"]["policy"]
        == "deterministic_read_only_evidence"
    )

    assert (
        contract["layers"]["consumer"]["policy"]
        == "read_only_no_control_authority"
    )


def test_normalized_contract_covers_backtest_features():
    contract = (
        get_historical_market_data_contract()
    )

    normalized = contract[
        "layers"
    ][
        "normalized"
    ]

    assert set(
        NORMALIZED_MARKET_FEATURE_FIELDS
    ) >= {
        "price_usd",
        "liquidity_usd",
        "volume_24h_usd",
        "buys_24h",
        "sells_24h",
    }

    assert (
        normalized["timestamp_policy"]
        == TIMESTAMP_POLICY
    )


def test_legacy_backtest_mapping_preserves_current_contract():
    assert LEGACY_BACKTEST_FIELD_MAP == {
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


def test_missing_features_are_never_fabricated():
    contract = (
        get_historical_market_data_contract()
    )

    assert (
        MISSING_MARKET_FEATURE_POLICY
        == "explicit_null_never_fabricate"
    )

    assert (
        contract[
            "layers"
        ][
            "normalized"
        ][
            "missing_feature_policy"
        ]
        == "explicit_null_never_fabricate"
    )


def test_raw_contract_requires_provenance_and_integrity():
    raw = (
        get_historical_market_data_contract()
        ["layers"]["raw"]
    )

    assert {
        "provider",
        "provider_request_id",
        "request_parameters",
        "collected_at",
        "raw_payload_sha256",
        "payload",
    } <= set(
        raw["required_fields"]
    )


def test_dataset_requires_identity_and_provenance():
    dataset = (
        get_historical_market_data_contract()
        ["layers"]["dataset"]
    )

    assert {
        "dataset_id",
        "dataset_fingerprint",
        "source_providers",
        "observation_count",
        "time_range",
        "feature_coverage",
        "provenance",
    } <= set(
        dataset[
            "required_metadata_fields"
        ]
    )


def test_contract_copy_cannot_mutate_canonical_definition():
    first = (
        get_historical_market_data_contract()
    )

    first[
        "layers"
    ][
        "normalized"
    ][
        "market_feature_fields"
    ].append(
        "invented_feature"
    )

    second = (
        get_historical_market_data_contract()
    )

    assert (
        "invented_feature"
        not in second[
            "layers"
        ][
            "normalized"
        ][
            "market_feature_fields"
        ]
    )


def test_validation_rejects_schema_version_drift():
    contract = (
        get_historical_market_data_contract()
    )

    contract[
        "layers"
    ][
        "normalized"
    ][
        "schema_version"
    ] = "future_unapproved_schema"

    with pytest.raises(
        ValueError,
        match="normalized schema version",
    ):
        validate_historical_market_data_contract(
            contract
        )


def test_validation_rejects_feature_contract_drift():
    contract = (
        get_historical_market_data_contract()
    )

    contract[
        "layers"
    ][
        "normalized"
    ][
        "market_feature_fields"
    ].append(
        "fabricated_alpha"
    )

    with pytest.raises(
        ValueError,
        match="market feature contract drifted",
    ):
        validate_historical_market_data_contract(
            contract
        )


def test_validation_rejects_missing_feature_policy_drift():
    contract = (
        get_historical_market_data_contract()
    )

    contract[
        "layers"
    ][
        "normalized"
    ][
        "missing_feature_policy"
    ] = "fill_with_zero"

    with pytest.raises(
        ValueError,
        match="non-fabricating",
    ):
        validate_historical_market_data_contract(
            contract
        )


def test_validation_rejects_enabled_safety_authority():
    contract = (
        get_historical_market_data_contract()
    )

    contract[
        "safety"
    ][
        "real_money_execution_allowed"
    ] = True

    with pytest.raises(
        ValueError,
        match="control authority",
    ):
        validate_historical_market_data_contract(
            contract
        )


def test_consumer_is_strictly_read_only():
    consumer = (
        get_historical_market_data_contract()
        ["layers"]["consumer"]
    )

    assert (
        consumer["can_mutate_source"]
        is False
    )

    assert (
        consumer["can_mutate_dataset"]
        is False
    )

    assert (
        consumer["can_mutate_champion"]
        is False
    )

    assert (
        consumer["can_select_strategy"]
        is False
    )

    assert (
        consumer["can_execute_trades"]
        is False
    )


def test_phase7_contract_has_zero_control_authority():
    assert (
        HISTORICAL_DATA_PIPELINE_CONTROL_AUTHORITY
        is False
    )

    assert (
        AUTOMATIC_CHAMPION_PROMOTION_ALLOWED
        is False
    )

    assert (
        UNATTENDED_PROMOTION_ALLOWED
        is False
    )

    assert (
        AUTOMATIC_ROLLBACK_ALLOWED
        is False
    )

    assert (
        REAL_MONEY_EXECUTION_ALLOWED
        is False
    )

    assert (
        HISTORICAL_DATA_CAN_MUTATE_CHAMPION
        is False
    )

    assert (
        HISTORICAL_DATA_CAN_SELECT_STRATEGY
        is False
    )

    assert (
        HISTORICAL_DATA_CAN_EXECUTE_TRADES
        is False
    )

    assert (
        HISTORICAL_DATA_CAN_REPAIR_SOURCE_EVIDENCE
        is False
    )
