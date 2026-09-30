import statistics

from python.bootstrap_confidence import (
    bootstrap_mean_confidence_interval,
)
from python.effect_size import (
    paired_effect_size,
)
from python.sample_quality import (
    valid_numeric_sample,
)
from python.statistical_evidence_models import (
    StatisticalComparison,
)


PAIRED_STATISTICAL_COMPARISON_VERSION = (
    "paired_statistical_comparison_v1"
)


def compare_paired_evidence(
    reference,
    comparison,
    *,
    iterations=2000,
    confidence_level=0.95,
    seed=14001,
):
    reference = valid_numeric_sample(
        reference
    )

    comparison = valid_numeric_sample(
        comparison
    )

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

    effect = paired_effect_size(
        reference,
        comparison,
    )

    interval = (
        bootstrap_mean_confidence_interval(
            differences,
            iterations=iterations,
            confidence_level=confidence_level,
            seed=seed,
        )
    )

    return StatisticalComparison(
        sample_size=len(differences),
        mean_difference=float(
            statistics.mean(differences)
        ),
        median_difference=float(
            statistics.median(differences)
        ),
        standardized_mean_difference=(
            effect.standardized_mean_difference
        ),
        confidence_interval=interval,
    )
