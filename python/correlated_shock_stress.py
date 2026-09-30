from dataclasses import dataclass
import math


CORRELATED_SHOCK_STRESS_VERSION = (
    "correlated_shock_stress_v1"
)


@dataclass(frozen=True)
class CorrelatedShockResult:
    starting_value_usd: float
    ending_value_usd: float
    loss_usd: float
    loss_pct: float


def apply_correlated_shock(
    position_values_usd,
    *,
    shock_pct: float,
) -> CorrelatedShockResult:
    values = tuple(
        float(value)
        for value in position_values_usd
    )

    if (
        not values
        or not all(
            math.isfinite(value)
            and value >= 0
            for value in values
        )
    ):
        raise ValueError(
            "position values must be "
            "finite non-negative"
        )

    if (
        not math.isfinite(shock_pct)
        or not -100 <= shock_pct <= 1000
    ):
        raise ValueError(
            "shock_pct out of range"
        )

    starting = sum(
        values
    )

    ending = sum(
        value
        * (
            1
            + shock_pct / 100.0
        )
        for value in values
    )

    loss = (
        starting - ending
    )

    return CorrelatedShockResult(
        starting_value_usd=starting,
        ending_value_usd=ending,
        loss_usd=loss,
        loss_pct=(
            loss / starting * 100
            if starting
            else 0.0
        ),
    )
