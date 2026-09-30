from python.execution_cost_stress import (
    stress_execution_costs,
)


def test_cost_stress_increases_costs():
    baseline = stress_execution_costs(
        requested_usd=100,
        base_fee_usd=0.1,
        base_slippage_pct=1,
        base_latency_ms=100,
    )

    stressed = stress_execution_costs(
        requested_usd=100,
        base_fee_usd=0.1,
        base_slippage_pct=1,
        base_latency_ms=100,
        fee_multiplier=2,
        slippage_multiplier=3,
        latency_multiplier=4,
    )

    assert (
        stressed.total_cost_usd
        > baseline.total_cost_usd
    )

    assert stressed.latency_ms == 400
