from dataclasses import dataclass
import statistics

from python.sample_quality import (
    valid_numeric_sample,
)


EFFECT_SIZE_VERSION = "effect_size_v1"


@dataclass(frozen=True)
class PairedEffectSize:
    sample_size: int
    mean_difference: float
    median_difference: float
    difference_stddev: float
    standardized_mean_difference: float | None


def paired_effect_size(
    reference,
    comparison,
):
    reference = valid_numeric_sample(reference)
    comparison = valid_numeric_sample(comparison)

    if len(reference) != len(comparison):
        raise ValueError(
            "paired samples must have equal length"
        )

    if len(reference) < 2:
        raise ValueError(
            "at least two paired observations required"
        )

    differences = tuple(
        right - left
        for left, right in zip(
            reference,
            comparison,
        )
    )

    mean_difference = float(
        statistics.mean(differences)
    )

    median_difference = float(
        statistics.median(differences)
    )

    stddev = float(
        statistics.stdev(differences)
    )

    standardized = (
        mean_difference / stddev
        if stddev > 0.0
        else None
    )

    return PairedEffectSize(
        sample_size=len(differences),
        mean_difference=mean_difference,
        median_difference=median_difference,
        difference_stddev=stddev,
        standardized_mean_difference=standardized,
    )
