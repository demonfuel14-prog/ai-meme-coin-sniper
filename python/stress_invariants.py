from dataclasses import dataclass
import math
from typing import Mapping


STRESS_INVARIANTS_VERSION = (
    "stress_invariants_v1"
)


@dataclass(frozen=True)
class InvariantReport:
    passed: bool
    violations: tuple[str, ...]


def check_stress_invariants(
    metrics: Mapping[
        str,
        float,
    ],
    *,
    max_exposure_pct: float | None = None,
) -> InvariantReport:
    violations = []

    for key, value in metrics.items():
        if isinstance(value, bool):
            continue

        if (
            isinstance(
                value,
                (int, float),
            )
            and not math.isfinite(
                float(value)
            )
        ):
            violations.append(
                f"{key}:non_finite"
            )

    cash = metrics.get(
        "cash_usd"
    )

    if (
        cash is not None
        and cash < -1e-9
    ):
        violations.append(
            "cash_usd:negative"
        )

    equity = metrics.get(
        "equity_usd"
    )

    if (
        equity is not None
        and equity < -1e-9
    ):
        violations.append(
            "equity_usd:negative"
        )

    exposure = metrics.get(
        "exposure_pct"
    )

    if (
        max_exposure_pct is not None
        and exposure is not None
        and exposure
        > max_exposure_pct + 1e-9
    ):
        violations.append(
            "exposure_pct:limit"
        )

    return InvariantReport(
        passed=not violations,
        violations=tuple(
            violations
        ),
    )
