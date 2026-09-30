import pytest

from python.position_portfolio_risk_contract import (
    PORTFOLIO_RISK_DECISIONS,
    PORTFOLIO_RISK_DIMENSIONS,
    PORTFOLIO_RISK_SAFETY_BOUNDARIES,
    POSITION_PORTFOLIO_RISK_CONTRACT_VERSION,
    validate_portfolio_risk_decision,
)


def test_contract_version():
    assert (
        POSITION_PORTFOLIO_RISK_CONTRACT_VERSION
        == "position_portfolio_risk_contract_v1"
    )


def test_decision_states():
    assert PORTFOLIO_RISK_DECISIONS == (
        "ALLOW",
        "CAP",
        "BLOCK",
    )


def test_core_risk_dimensions_present():
    assert "single_position_concentration" in PORTFOLIO_RISK_DIMENSIONS
    assert "gross_portfolio_exposure" in PORTFOLIO_RISK_DIMENSIONS
    assert "portfolio_drawdown" in PORTFOLIO_RISK_DIMENSIONS


def test_invalid_decision_rejected():
    with pytest.raises(ValueError):
        validate_portfolio_risk_decision("TRADE")


def test_live_authority_forbidden():
    assert "no_wallet" in PORTFOLIO_RISK_SAFETY_BOUNDARIES
    assert "no_real_money" in PORTFOLIO_RISK_SAFETY_BOUNDARIES
    assert "no_leverage" in PORTFOLIO_RISK_SAFETY_BOUNDARIES
