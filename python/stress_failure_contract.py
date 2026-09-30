from dataclasses import dataclass


STRESS_FAILURE_CONTRACT_VERSION = (
    "stress_failure_contract_v1"
)

SIMULATION_ONLY = True
REAL_MONEY_ALLOWED = False
WALLET_AUTHORITY_ALLOWED = False
LIVE_ORDER_AUTHORITY_ALLOWED = False
LEVERAGE_ALLOWED = False
BORROWING_ALLOWED = False
AUTOMATIC_PROMOTION_ALLOWED = False
AUTOMATIC_ROLLBACK_ALLOWED = False

FAULT_KINDS = frozenset(
    {
        "execution_failure",
        "partial_fill",
        "liquidity_reduction",
        "fee_increase",
        "slippage_increase",
        "latency_increase",
        "data_corruption",
        "duplicate_event",
        "replay_interruption",
        "portfolio_shock",
        "regime_transition",
    }
)


@dataclass(frozen=True)
class StressSafetyBoundary:
    simulation_only: bool = True
    real_money_allowed: bool = False
    wallet_authority_allowed: bool = False
    live_order_authority_allowed: bool = False
    leverage_allowed: bool = False
    borrowing_allowed: bool = False
    automatic_promotion_allowed: bool = False
    automatic_rollback_allowed: bool = False


def safety_boundary() -> StressSafetyBoundary:
    return StressSafetyBoundary()
