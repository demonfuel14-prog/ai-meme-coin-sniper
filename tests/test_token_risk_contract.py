import pytest

from python.token_risk_contract import (
    RISK_CLASSIFICATIONS,
    SAFETY_BOUNDARIES,
    TOKEN_RISK_CONTRACT_VERSION,
    UNAVAILABLE_RISK_CHECKS,
    validate_token_risk_input,
)


def row():
    return {
        "timestamp": "2026-01-01T00:00:00Z",
        "address": "token",
        "name": "Token",
        "symbol": "TOK",
        "price": 1.0,
        "liquidity_usd": 50000,
        "volume_24h_usd": 60000,
        "buys_24h": 200,
        "sells_24h": 50,
    }


def test_contract_version():
    assert TOKEN_RISK_CONTRACT_VERSION == "token_risk_contract_v1"


def test_risk_states():
    assert RISK_CLASSIFICATIONS == ("PASS", "WARN", "BLOCK")


def test_missing_fields_fail_closed():
    value = row()
    del value["price"]

    with pytest.raises(ValueError):
        validate_token_risk_input(value)


def test_unavailable_checks_are_explicit():
    assert "holder_concentration" in UNAVAILABLE_RISK_CHECKS
    assert "honeypot_status" in UNAVAILABLE_RISK_CHECKS


def test_live_authority_is_forbidden():
    assert "no_wallet" in SAFETY_BOUNDARIES
    assert "no_real_money" in SAFETY_BOUNDARIES
