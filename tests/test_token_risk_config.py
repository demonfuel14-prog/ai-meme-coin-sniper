import pytest

from python.token_risk_config import TokenRiskConfig


def test_defaults_are_valid():
    config = TokenRiskConfig()
    assert config.risk_block_score == 60


def test_liquidity_order_is_validated():
    with pytest.raises(ValueError):
        TokenRiskConfig(
            liquidity_hard_block_usd=20000,
            liquidity_warning_usd=10000,
        )


def test_score_order_is_validated():
    with pytest.raises(ValueError):
        TokenRiskConfig(
            risk_warn_score=80,
            risk_block_score=60,
        )


def test_serialization_is_deterministic():
    assert TokenRiskConfig().to_dict() == TokenRiskConfig().to_dict()
