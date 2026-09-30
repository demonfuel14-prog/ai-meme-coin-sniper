from dataclasses import dataclass
import math


PARTIAL_FILL_LIQUIDITY_STRESS_VERSION = (
    "partial_fill_liquidity_stress_v1"
)


@dataclass(frozen=True)
class LiquidityStressResult:
    requested_usd: float
    stressed_liquidity_usd: float
    filled_usd: float
    fill_ratio: float
    partial_fill: bool
    rejected: bool


def stress_partial_fill(
    *,
    requested_usd: float,
    liquidity_usd: float,
    liquidity_multiplier: float = 1.0,
    max_liquidity_fraction: float = 0.10,
) -> LiquidityStressResult:
    values = (
        requested_usd,
        liquidity_usd,
        liquidity_multiplier,
        max_liquidity_fraction,
    )

    if not all(
        math.isfinite(value)
        for value in values
    ):
        raise ValueError(
            "inputs must be finite"
        )

    if (
        requested_usd < 0
        or liquidity_usd < 0
        or liquidity_multiplier < 0
    ):
        raise ValueError(
            "amounts and multiplier must be non-negative"
        )

    if not 0 < max_liquidity_fraction <= 1:
        raise ValueError(
            "max_liquidity_fraction must be in (0, 1]"
        )

    stressed = (
        liquidity_usd
        * liquidity_multiplier
    )

    capacity = (
        stressed
        * max_liquidity_fraction
    )

    filled = min(
        requested_usd,
        capacity,
    )

    ratio = (
        filled / requested_usd
        if requested_usd
        else 0.0
    )

    return LiquidityStressResult(
        requested_usd=requested_usd,
        stressed_liquidity_usd=stressed,
        filled_usd=filled,
        fill_ratio=ratio,
        partial_fill=(
            0 < filled < requested_usd
        ),
        rejected=(
            requested_usd > 0
            and filled <= 0
        ),
    )
