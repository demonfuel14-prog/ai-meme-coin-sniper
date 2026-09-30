from dataclasses import dataclass
import math

BACKTEST_POSITION_SIZING_VERSION = "backtest_position_sizing_v1"


@dataclass(frozen=True)
class PositionSizeDecision:
    requested_usd: float
    available_cash_usd: float
    target_position_usd: float
    capital_limited: bool


class FixedDollarPositionSizer:
    version = BACKTEST_POSITION_SIZING_VERSION

    def __init__(self, fee_reserve_fraction: float = 0.01):
        if not 0 < fee_reserve_fraction < 1:
            raise ValueError("fee reserve fraction must be between zero and one")
        self.fee_reserve_fraction = fee_reserve_fraction

    def determine(
        self,
        *,
        available_cash_usd: float,
        target_position_usd: float,
    ) -> PositionSizeDecision:
        for value in (available_cash_usd, target_position_usd):
            if not math.isfinite(float(value)):
                raise ValueError("capital values must be finite")

        if available_cash_usd < 0:
            raise ValueError("available cash cannot be negative")

        if target_position_usd <= 0:
            raise ValueError("target position must be positive")

        maximum = available_cash_usd * (
            1.0 - self.fee_reserve_fraction
        )

        requested = max(
            0.0,
            min(target_position_usd, maximum),
        )

        return PositionSizeDecision(
            requested_usd=requested,
            available_cash_usd=available_cash_usd,
            target_position_usd=target_position_usd,
            capital_limited=requested < target_position_usd,
        )