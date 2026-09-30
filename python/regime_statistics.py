from dataclasses import dataclass

from python.descriptive_statistics import (
    describe_sample,
)


REGIME_STATISTICS_VERSION = (
    "regime_statistics_v1"
)


@dataclass(frozen=True)
class RegimeStatistics:
    regime: str
    statistics: object


def stratify_statistics_by_regime(
    regime_values,
):
    if not regime_values:
        raise ValueError(
            "regime evidence required"
        )

    results = []

    for regime in sorted(regime_values):
        if (
            not isinstance(regime, str)
            or not regime.strip()
        ):
            raise ValueError(
                "regime names must be non-empty strings"
            )

        results.append(
            RegimeStatistics(
                regime=regime,
                statistics=describe_sample(
                    regime_values[regime]
                ),
            )
        )

    return tuple(results)
