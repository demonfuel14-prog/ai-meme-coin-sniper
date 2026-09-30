import statistics

from python.sample_quality import (
    valid_numeric_sample,
)
from python.statistical_evidence_models import (
    DescriptiveStatistics,
)


DESCRIPTIVE_STATISTICS_VERSION = (
    "descriptive_statistics_v1"
)


def describe_sample(values):
    sample = valid_numeric_sample(values)

    if not sample:
        raise ValueError(
            "at least one valid observation required"
        )

    stddev = (
        statistics.stdev(sample)
        if len(sample) >= 2
        else 0.0
    )

    return DescriptiveStatistics(
        count=len(sample),
        mean=float(statistics.mean(sample)),
        median=float(statistics.median(sample)),
        sample_stddev=float(stddev),
        minimum=float(min(sample)),
        maximum=float(max(sample)),
    )
