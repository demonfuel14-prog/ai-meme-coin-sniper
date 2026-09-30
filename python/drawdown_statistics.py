from dataclasses import dataclass
import math

from python.sample_quality import (
    valid_numeric_sample,
)


DRAWDOWN_STATISTICS_VERSION = (
    "drawdown_statistics_v1"
)


@dataclass(frozen=True)
class DrawdownStatistics:
    observations: int
    maximum_drawdown_pct: float
    longest_underwater_observations: int
    ending_equity: float
    peak_equity: float


def analyze_drawdowns(equity_curve):
    equity = valid_numeric_sample(
        equity_curve
    )

    if not equity:
        raise ValueError(
            "equity curve required"
        )

    if any(value < 0.0 for value in equity):
        raise ValueError(
            "equity values cannot be negative"
        )

    peak = equity[0]
    maximum_drawdown = 0.0
    current_underwater = 0
    longest_underwater = 0

    for value in equity:
        peak = max(
            peak,
            value,
        )

        if peak > 0.0:
            drawdown = (
                (peak - value)
                / peak
                * 100.0
            )
        else:
            drawdown = 0.0

        maximum_drawdown = max(
            maximum_drawdown,
            drawdown,
        )

        if value < peak:
            current_underwater += 1
            longest_underwater = max(
                longest_underwater,
                current_underwater,
            )
        else:
            current_underwater = 0

    return DrawdownStatistics(
        observations=len(equity),
        maximum_drawdown_pct=float(
            maximum_drawdown
        ),
        longest_underwater_observations=(
            longest_underwater
        ),
        ending_equity=float(
            equity[-1]
        ),
        peak_equity=float(
            max(equity)
        ),
    )
