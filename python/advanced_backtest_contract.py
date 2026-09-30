"""Versioned contract for Phase 8 advanced backtesting."""

from python.historical_observation_schema import (
    BACKTEST_COMPATIBILITY_FIELDS,
)

ADVANCED_BACKTEST_CONTRACT_VERSION = "advanced_backtest_contract_v1"

ADVANCED_BACKTEST_REQUIRED_FIELDS = tuple(
    BACKTEST_COMPATIBILITY_FIELDS
)

EXECUTION_REALISM_FEATURES = (
    "trading_fees",
    "network_fees",
    "slippage",
    "liquidity_constraints",
    "execution_latency",
    "transaction_failures",
    "partial_fills",
)

PROTECTED_BACKTEST_BOUNDARIES = {
    "historical_data_read_only": True,
    "chronological_replay_required": True,
    "lookahead_allowed": False,
    "deterministic_seed_required": True,
    "wallet_authority": False,
    "real_money_execution": False,
    "champion_promotion_authority": False,
    "rollback_authority": False,
    "automatic_strategy_selection": False,
}


def contract_snapshot() -> dict:
    return {
        "version": ADVANCED_BACKTEST_CONTRACT_VERSION,
        "required_fields": ADVANCED_BACKTEST_REQUIRED_FIELDS,
        "execution_realism_features": EXECUTION_REALISM_FEATURES,
        "protected_boundaries": dict(PROTECTED_BACKTEST_BOUNDARIES),
    }