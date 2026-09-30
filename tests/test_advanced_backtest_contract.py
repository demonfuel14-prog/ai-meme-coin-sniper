from python.advanced_backtest_contract import (
    ADVANCED_BACKTEST_CONTRACT_VERSION,
    ADVANCED_BACKTEST_REQUIRED_FIELDS,
    EXECUTION_REALISM_FEATURES,
    PROTECTED_BACKTEST_BOUNDARIES,
    contract_snapshot,
)
from python.historical_observation_schema import (
    BACKTEST_COMPATIBILITY_FIELDS,
)


def test_contract_version():
    assert ADVANCED_BACKTEST_CONTRACT_VERSION == "advanced_backtest_contract_v1"


def test_phase7_contract_is_preserved_exactly():
    assert ADVANCED_BACKTEST_REQUIRED_FIELDS == BACKTEST_COMPATIBILITY_FIELDS


def test_realistic_execution_requirements():
    assert {
        "trading_fees",
        "network_fees",
        "slippage",
        "liquidity_constraints",
        "execution_latency",
        "transaction_failures",
        "partial_fills",
    } <= set(EXECUTION_REALISM_FEATURES)


def test_backtesting_has_zero_control_authority():
    assert PROTECTED_BACKTEST_BOUNDARIES["historical_data_read_only"] is True
    assert PROTECTED_BACKTEST_BOUNDARIES["chronological_replay_required"] is True
    assert PROTECTED_BACKTEST_BOUNDARIES["lookahead_allowed"] is False
    assert PROTECTED_BACKTEST_BOUNDARIES["wallet_authority"] is False
    assert PROTECTED_BACKTEST_BOUNDARIES["real_money_execution"] is False
    assert PROTECTED_BACKTEST_BOUNDARIES["champion_promotion_authority"] is False
    assert PROTECTED_BACKTEST_BOUNDARIES["rollback_authority"] is False
    assert PROTECTED_BACKTEST_BOUNDARIES["automatic_strategy_selection"] is False


def test_snapshot_is_deterministic():
    assert contract_snapshot() == contract_snapshot()