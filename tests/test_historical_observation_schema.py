from python.historical_observation_schema import (
    BACKTEST_COMPATIBILITY_FIELDS,
    CANONICAL_HISTORICAL_OBSERVATION_FIELDS,
    HISTORICAL_OBSERVATION_LAYER,
    HISTORICAL_OBSERVATION_SCHEMA,
    HISTORICAL_OBSERVATION_SCHEMA_VERSION,
    NULLABLE_FIELDS,
    REQUIRED_NON_NULL_FIELDS,
    TRANSACTION_WINDOWS,
)


def test_historical_observation_schema_is_explicitly_versioned():
    assert HISTORICAL_OBSERVATION_SCHEMA_VERSION == (
        "historical_market_observation_v1"
    )
    assert HISTORICAL_OBSERVATION_LAYER == "normalized"
    assert (
        HISTORICAL_OBSERVATION_SCHEMA["schema_version"]
        == HISTORICAL_OBSERVATION_SCHEMA_VERSION
    )


def test_canonical_field_order_is_deterministic_and_duplicate_free():
    fields = CANONICAL_HISTORICAL_OBSERVATION_FIELDS

    assert isinstance(fields, tuple)
    assert len(fields) == len(set(fields))
    assert HISTORICAL_OBSERVATION_SCHEMA["field_order"] == fields


def test_existing_backtest_minimum_contract_is_preserved():
    expected = {
        "timestamp",
        "address",
        "name",
        "symbol",
        "price",
        "liquidity_usd",
        "volume_24h_usd",
        "buys_24h",
        "sells_24h",
    }

    assert set(BACKTEST_COMPATIBILITY_FIELDS) == expected
    assert expected.issubset(CANONICAL_HISTORICAL_OBSERVATION_FIELDS)


def test_token_pair_and_source_identity_are_explicit():
    required = {
        "schema_version",
        "timestamp",
        "chain_id",
        "address",
        "pair_address",
        "source_provider",
        "collected_at",
    }

    assert set(REQUIRED_NON_NULL_FIELDS) == required
    assert required.issubset(CANONICAL_HISTORICAL_OBSERVATION_FIELDS)


def test_price_liquidity_volume_and_market_features_are_explicit():
    expected = {
        "price",
        "price_native",
        "liquidity_usd",
        "volume_5m_usd",
        "volume_1h_usd",
        "volume_6h_usd",
        "volume_24h_usd",
        "fdv_usd",
        "market_cap_usd",
        "pair_created_at",
    }

    assert expected.issubset(CANONICAL_HISTORICAL_OBSERVATION_FIELDS)


def test_buy_sell_and_transaction_windows_are_explicit():
    assert TRANSACTION_WINDOWS == ("5m", "1h", "6h", "24h")

    for window in TRANSACTION_WINDOWS:
        assert f"buys_{window}" in CANONICAL_HISTORICAL_OBSERVATION_FIELDS
        assert f"sells_{window}" in CANONICAL_HISTORICAL_OBSERVATION_FIELDS
        assert (
            f"transactions_{window}"
            in CANONICAL_HISTORICAL_OBSERVATION_FIELDS
        )


def test_missing_provider_values_are_explicitly_nullable():
    assert set(NULLABLE_FIELDS).isdisjoint(REQUIRED_NON_NULL_FIELDS)

    assert (
        set(NULLABLE_FIELDS) | set(REQUIRED_NON_NULL_FIELDS)
        == set(CANONICAL_HISTORICAL_OBSERVATION_FIELDS)
    )

    assert "price" in NULLABLE_FIELDS
    assert "liquidity_usd" in NULLABLE_FIELDS
    assert "volume_24h_usd" in NULLABLE_FIELDS
    assert "buys_24h" in NULLABLE_FIELDS
    assert "sells_24h" in NULLABLE_FIELDS


def test_schema_contains_no_trading_or_champion_control_authority():
    forbidden_fragments = (
        "private_key",
        "wallet_secret",
        "submit_trade",
        "execute_trade",
        "promote_champion",
        "rollback_champion",
        "authorize_promotion",
    )

    lowered_fields = {
        field.lower()
        for field in CANONICAL_HISTORICAL_OBSERVATION_FIELDS
    }

    for forbidden in forbidden_fragments:
        assert forbidden not in lowered_fields


def test_schema_manifest_references_only_declared_fields():
    canonical = set(CANONICAL_HISTORICAL_OBSERVATION_FIELDS)

    assert set(
        HISTORICAL_OBSERVATION_SCHEMA["required_non_null_fields"]
    ).issubset(canonical)

    assert set(
        HISTORICAL_OBSERVATION_SCHEMA["nullable_fields"]
    ).issubset(canonical)

    assert set(
        HISTORICAL_OBSERVATION_SCHEMA["backtest_compatibility_fields"]
    ).issubset(canonical)


def test_schema_missing_value_policy_forbids_fabrication():
    policy = HISTORICAL_OBSERVATION_SCHEMA["missing_value_policy"].lower()

    assert "explicit none" in policy
    assert "never fabricate" in policy