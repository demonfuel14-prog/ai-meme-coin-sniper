from dataclasses import dataclass

from python.descriptive_statistics import (
    describe_sample,
)


SEED_ENSEMBLE_STATISTICS_VERSION = (
    "seed_ensemble_statistics_v1"
)


@dataclass(frozen=True)
class SeedEnsembleStatistics:
    seed_count: int
    statistics: object
    between_seed_range: float


def analyze_seed_ensemble(
    seed_values,
):
    if not seed_values:
        raise ValueError(
            "seed evidence required"
        )

    seeds = tuple(
        sorted(seed_values)
    )

    values = tuple(
        float(seed_values[seed])
        for seed in seeds
    )

    stats = describe_sample(values)

    return SeedEnsembleStatistics(
        seed_count=len(seeds),
        statistics=stats,
        between_seed_range=(
            stats.maximum
            - stats.minimum
        ),
    )
