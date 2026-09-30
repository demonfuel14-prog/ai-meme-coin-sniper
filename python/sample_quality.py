import math

from python.statistical_evidence_models import (
    SampleQualityReport,
)


SAMPLE_QUALITY_VERSION = "sample_quality_v1"


def valid_numeric_sample(values):
    valid = []

    for value in values:
        if isinstance(value, bool):
            continue

        if not isinstance(value, (int, float)):
            continue

        numeric = float(value)

        if not math.isfinite(numeric):
            continue

        valid.append(numeric)

    return tuple(valid)


def evaluate_sample_quality(
    values,
    minimum_required=30,
):
    if (
        not isinstance(minimum_required, int)
        or isinstance(minimum_required, bool)
        or minimum_required < 2
    ):
        raise ValueError(
            "minimum_required must be an integer >= 2"
        )

    values = tuple(values)
    valid = valid_numeric_sample(values)

    return SampleQualityReport(
        total_observations=len(values),
        valid_observations=len(valid),
        invalid_observations=len(values) - len(valid),
        minimum_required=minimum_required,
        sufficient=len(valid) >= minimum_required,
    )
