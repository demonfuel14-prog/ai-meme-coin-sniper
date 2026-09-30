from dataclasses import dataclass
import statistics

from python.sample_quality import (
    valid_numeric_sample,
)


ROBUSTNESS_ANALYSIS_VERSION = (
    "robustness_analysis_v1"
)


@dataclass(frozen=True)
class RobustnessEstimate:
    trim_fraction: float
    estimate: float


@dataclass(frozen=True)
class RobustnessReport:
    estimates: tuple[RobustnessEstimate, ...]
    estimate_range: float


def _trimmed_mean(values, fraction):
    values = sorted(values)

    trim = int(
        len(values) * fraction
    )

    if trim == 0:
        retained = values
    else:
        retained = values[
            trim:
            len(values) - trim
        ]

    if not retained:
        raise ValueError(
            "trim fraction removes all observations"
        )

    return float(
        statistics.mean(retained)
    )


def evaluate_robustness(
    values,
    trim_fractions=(
        0.0,
        0.05,
        0.10,
        0.20,
    ),
):
    sample = valid_numeric_sample(values)

    if len(sample) < 2:
        raise ValueError(
            "at least two observations required"
        )

    estimates = []

    for fraction in trim_fractions:
        fraction = float(fraction)

        if not 0.0 <= fraction < 0.5:
            raise ValueError(
                "trim fractions must be in [0, 0.5)"
            )

        estimates.append(
            RobustnessEstimate(
                trim_fraction=fraction,
                estimate=_trimmed_mean(
                    sample,
                    fraction,
                ),
            )
        )

    values_only = tuple(
        item.estimate
        for item in estimates
    )

    return RobustnessReport(
        estimates=tuple(estimates),
        estimate_range=(
            max(values_only)
            - min(values_only)
        ),
    )
