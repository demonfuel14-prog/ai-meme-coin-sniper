from dataclasses import dataclass

from python.sample_quality import (
    valid_numeric_sample,
)


DISTRIBUTION_STATISTICS_VERSION = (
    "distribution_statistics_v1"
)


@dataclass(frozen=True)
class DistributionStatistics:
    count: int
    p05: float
    p25: float
    p50: float
    p75: float
    p95: float
    downside_frequency: float
    minimum: float
    maximum: float


def _quantile(values, probability):
    values = sorted(values)

    if not values:
        raise ValueError("values required")

    position = probability * (
        len(values) - 1
    )

    lower = int(position)
    upper = min(
        lower + 1,
        len(values) - 1,
    )

    fraction = position - lower

    return float(
        values[lower]
        + (
            values[upper]
            - values[lower]
        )
        * fraction
    )


def distribution_statistics(values):
    sample = valid_numeric_sample(values)

    if not sample:
        raise ValueError(
            "at least one valid observation required"
        )

    downside = sum(
        value < 0.0
        for value in sample
    )

    return DistributionStatistics(
        count=len(sample),
        p05=_quantile(sample, 0.05),
        p25=_quantile(sample, 0.25),
        p50=_quantile(sample, 0.50),
        p75=_quantile(sample, 0.75),
        p95=_quantile(sample, 0.95),
        downside_frequency=(
            downside / len(sample)
        ),
        minimum=float(min(sample)),
        maximum=float(max(sample)),
    )
