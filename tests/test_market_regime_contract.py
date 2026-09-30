import pytest

from python.market_regime_contract import (
    ACTIVITY_LABELS,
    LIQUIDITY_LABELS,
    MARKET_REGIME_CONTRACT_VERSION,
    REGIME_DIMENSIONS,
    SAFETY_BOUNDARIES,
    TREND_LABELS,
    VOLATILITY_LABELS,
    validate_regime_input,
)


def valid_row():
    return {
        "timestamp": "2026-01-01T00:00:00Z",
        "address": "token",
        "name": "Token",
        "symbol": "TOK",
        "price": 1.0,
        "liquidity_usd": 50000.0,
        "volume_24h_usd": 60000.0,
        "buys_24h": 200,
        "sells_24h": 50,
    }


def test_contract_is_versioned():
    assert MARKET_REGIME_CONTRACT_VERSION == "market_regime_contract_v1"


def test_dimensions_are_frozen():
    assert REGIME_DIMENSIONS == (
        "volatility",
        "trend",
        "liquidity",
        "activity",
    )


def test_labels_include_insufficient_state():
    for labels in (
        VOLATILITY_LABELS,
        TREND_LABELS,
        LIQUIDITY_LABELS,
        ACTIVITY_LABELS,
    ):
        assert "INSUFFICIENT" in labels


def test_missing_input_fails_closed():
    row = valid_row()
    del row["price"]

    with pytest.raises(ValueError):
        validate_regime_input(row)


def test_safety_contract_blocks_live_authority():
    assert "no_wallet" in SAFETY_BOUNDARIES
    assert "no_real_money" in SAFETY_BOUNDARIES
    assert "no_regime_driven_execution" in SAFETY_BOUNDARIES
