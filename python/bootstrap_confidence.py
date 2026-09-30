import random
import statistics

from python.sample_quality import (
    valid_numeric_sample,
)
from python.statistical_evidence_models import (
    ConfidenceInterval,
)


BOOTSTRAP_CONFIDENCE_VERSION = (
    "bootstrap_confidence_v1"
)


def _quantile(sorted_values, probability):
    if not sorted_values:
        raise ValueError("values required")

    if not 0.0 <= probability <= 1.0:
        raise ValueError(
            "probability must be in [0, 1]"
        )

    if len(sorted_values) == 1:
        return float(sorted_values[0])

    position = probability * (
        len(sorted_values) - 1
    )

    lower = int(position)
    upper = min(
        lower + 1,
        len(sorted_values) - 1,
    )

    fraction = position - lower

    return float(
        sorted_values[lower]
        + (
            sorted_values[upper]
            - sorted_values[lower]
        )
        * fraction
    )


def bootstrap_mean_confidence_interval(
    values,
    *,
    iterations=2000,
    confidence_level=0.95,
    seed=14001,
):
    sample = valid_numeric_sample(values)

    if len(sample) < 2:
        raise ValueError(
            "at least two valid observations required"
        )

    if (
        not isinstance(iterations, int)
        or isinstance(iterations, bool)
        or iterations < 100
    ):
        raise ValueError(
            "iterations must be >= 100"
        )

    if not 0.0 < confidence_level < 1.0:
        raise ValueError(
            "confidence_level must be between 0 and 1"
        )

    rng = random.Random(seed)
    size = len(sample)

    means = []

    for _ in range(iterations):
        resample = [
            sample[rng.randrange(size)]
            for _ in range(size)
        ]

        means.append(
            float(statistics.mean(resample))
        )

    means.sort()

    alpha = 1.0 - confidence_level

    return ConfidenceInterval(
        estimate=float(statistics.mean(sample)),
        lower=_quantile(
            means,
            alpha / 2.0,
        ),
        upper=_quantile(
            means,
            1.0 - alpha / 2.0,
        ),
        confidence_level=confidence_level,
        iterations=iterations,
        seed=seed,
    )
