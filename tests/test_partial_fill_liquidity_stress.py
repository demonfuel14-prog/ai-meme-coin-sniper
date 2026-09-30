from python.partial_fill_liquidity_stress import (
    stress_partial_fill,
)


def test_liquidity_stress_can_force_partial_fill():
    result = stress_partial_fill(
        requested_usd=100,
        liquidity_usd=500,
        liquidity_multiplier=0.5,
        max_liquidity_fraction=0.1,
    )

    assert result.filled_usd == 25
    assert result.fill_ratio == 0.25
    assert result.partial_fill is True
    assert result.rejected is False
