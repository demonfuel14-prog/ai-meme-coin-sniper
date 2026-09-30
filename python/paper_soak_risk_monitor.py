from dataclasses import dataclass
import math


PAPER_SOAK_RISK_MONITOR_VERSION = (
    "paper_soak_risk_monitor_v1"
)


@dataclass(frozen=True)
class PaperSoakRiskObservation:
    passed: bool
    violations: tuple[str, ...]


def observe_paper_risk(
    *,
    cash_usd,
    equity_usd,
    exposure_pct,
    max_exposure_pct,
):
    values = (
        cash_usd,
        equity_usd,
        exposure_pct,
        max_exposure_pct,
    )

    if not all(
        math.isfinite(float(value))
        for value in values
    ):
        raise ValueError(
            "risk values must be finite"
        )

    if max_exposure_pct < 0:
        raise ValueError(
            "max_exposure_pct cannot be negative"
        )

    violations = []

    if cash_usd < -1e-9:
        violations.append(
            "NEGATIVE_CASH"
        )

    if equity_usd < -1e-9:
        violations.append(
            "NEGATIVE_EQUITY"
        )

    if exposure_pct < -1e-9:
        violations.append(
            "NEGATIVE_EXPOSURE"
        )

    if (
        exposure_pct
        > max_exposure_pct + 1e-9
    ):
        violations.append(
            "EXPOSURE_LIMIT"
        )

    return PaperSoakRiskObservation(
        passed=not violations,
        violations=tuple(violations),
    )
