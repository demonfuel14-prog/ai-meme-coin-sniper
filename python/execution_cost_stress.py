from dataclasses import dataclass
import math


EXECUTION_COST_STRESS_VERSION = (
    "execution_cost_stress_v1"
)


@dataclass(frozen=True)
class ExecutionCostStressResult:
    fee_usd: float
    slippage_pct: float
    latency_ms: float
    total_cost_usd: float


def stress_execution_costs(
    *,
    requested_usd: float,
    base_fee_usd: float,
    base_slippage_pct: float,
    base_latency_ms: float,
    fee_multiplier: float = 1.0,
    slippage_multiplier: float = 1.0,
    latency_multiplier: float = 1.0,
) -> ExecutionCostStressResult:
    values = (
        requested_usd,
        base_fee_usd,
        base_slippage_pct,
        base_latency_ms,
        fee_multiplier,
        slippage_multiplier,
        latency_multiplier,
    )

    if not all(
        math.isfinite(value)
        for value in values
    ):
        raise ValueError(
            "inputs must be finite"
        )

    if any(
        value < 0
        for value in values
    ):
        raise ValueError(
            "inputs must be non-negative"
        )

    fee = (
        base_fee_usd
        * fee_multiplier
    )

    slippage = (
        base_slippage_pct
        * slippage_multiplier
    )

    latency = (
        base_latency_ms
        * latency_multiplier
    )

    total = (
        fee
        + requested_usd
        * (slippage / 100.0)
    )

    return ExecutionCostStressResult(
        fee_usd=fee,
        slippage_pct=slippage,
        latency_ms=latency,
        total_cost_usd=total,
    )
