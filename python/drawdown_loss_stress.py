from dataclasses import dataclass
import math


DRAWDOWN_LOSS_STRESS_VERSION = (
    "drawdown_loss_stress_v1"
)


@dataclass(frozen=True)
class DrawdownStressResult:
    max_drawdown_usd: float
    max_drawdown_pct: float
    loss_budget_breached: bool


def evaluate_drawdown_stress(
    equity_curve,
    *,
    starting_equity_usd: float,
    max_loss_budget_usd: float,
) -> DrawdownStressResult:
    curve = tuple(
        float(value)
        for value in equity_curve
    )

    if (
        starting_equity_usd <= 0
        or max_loss_budget_usd < 0
    ):
        raise ValueError(
            "invalid limits"
        )

    if (
        not curve
        or not all(
            math.isfinite(value)
            and value >= 0
            for value in curve
        )
    ):
        raise ValueError(
            "equity curve must contain "
            "finite non-negative values"
        )

    peak = curve[0]
    max_drawdown = 0.0
    max_drawdown_pct = 0.0

    for value in curve:
        peak = max(
            peak,
            value,
        )

        drawdown = (
            peak - value
        )

        drawdown_pct = (
            drawdown / peak * 100
            if peak
            else 0.0
        )

        max_drawdown = max(
            max_drawdown,
            drawdown,
        )

        max_drawdown_pct = max(
            max_drawdown_pct,
            drawdown_pct,
        )

    final_loss = max(
        0.0,
        starting_equity_usd
        - curve[-1],
    )

    return DrawdownStressResult(
        max_drawdown_usd=max_drawdown,
        max_drawdown_pct=max_drawdown_pct,
        loss_budget_breached=(
            final_loss
            > max_loss_budget_usd
        ),
    )
