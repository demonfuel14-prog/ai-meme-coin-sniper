"""Phase 7 Step 10: fail-closed historical-data quality validation."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any, Mapping

from python.historical_data_integrity import HistoricalIntegrityResult
from python.historical_observation_schema import (
    BACKTEST_COMPATIBILITY_FIELDS,
    REQUIRED_NON_NULL_FIELDS,
)

HISTORICAL_DATA_QUALITY_VERSION = "historical_data_quality_v1"

CORE_PROFILE = "historical_core_v1"
LEGACY_BACKTEST_PROFILE = "legacy_backtest_v1"

QUALITY_PROFILES = {
    CORE_PROFILE: tuple(dict.fromkeys(
        REQUIRED_NON_NULL_FIELDS + ("price",)
    )),
    LEGACY_BACKTEST_PROFILE: tuple(dict.fromkeys(
        REQUIRED_NON_NULL_FIELDS + BACKTEST_COMPATIBILITY_FIELDS
    )),
}

NON_NEGATIVE_NUMERIC_FIELDS = (
    "price_native",
    "liquidity_usd",
    "volume_5m_usd",
    "volume_1h_usd",
    "volume_6h_usd",
    "volume_24h_usd",
    "fdv_usd",
    "market_cap_usd",
)

COUNT_FIELDS = (
    "buys_5m", "sells_5m",
    "buys_1h", "sells_1h",
    "buys_6h", "sells_6h",
    "buys_24h", "sells_24h",
    "transactions_5m", "transactions_1h",
    "transactions_6h", "transactions_24h",
)


class HistoricalDataQualityError(ValueError):
    pass


@dataclass(frozen=True)
class HistoricalDataQualityResult:
    observations: tuple[Mapping[str, Any], ...]
    quality_profile: str
    feature_available_counts: Mapping[str, int]
    observation_count: int


def _finite_number(value: Any, field: str) -> float:
    if isinstance(value, bool):
        raise HistoricalDataQualityError(f"{field} must be numeric")

    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise HistoricalDataQualityError(
            f"{field} must be numeric"
        ) from exc

    if not math.isfinite(number):
        raise HistoricalDataQualityError(f"{field} must be finite")

    return number


class HistoricalDataQualityValidator:
    version = HISTORICAL_DATA_QUALITY_VERSION

    def validate(
        self,
        integrity: HistoricalIntegrityResult,
        *,
        profile: str = CORE_PROFILE,
    ) -> HistoricalDataQualityResult:
        if not isinstance(integrity, HistoricalIntegrityResult):
            raise TypeError("integrity must be HistoricalIntegrityResult")

        if profile not in QUALITY_PROFILES:
            raise HistoricalDataQualityError(
                f"unknown quality profile: {profile}"
            )

        if not integrity.observations:
            raise HistoricalDataQualityError(
                "historical dataset contains no observations"
            )

        required = QUALITY_PROFILES[profile]
        availability: dict[str, int] = {}

        for index, observation in enumerate(integrity.observations):
            for field, value in observation.items():
                if value is not None:
                    availability[field] = availability.get(field, 0) + 1

            missing = [
                field
                for field in required
                if observation.get(field) is None
                or (
                    isinstance(observation.get(field), str)
                    and not observation[field].strip()
                )
            ]

            if missing:
                raise HistoricalDataQualityError(
                    f"observation {index} missing required fields "
                    f"for {profile}: {', '.join(missing)}"
                )

            price = _finite_number(observation["price"], "price")
            if price <= 0:
                raise HistoricalDataQualityError(
                    f"observation {index} price must be greater than zero"
                )

            for field in NON_NEGATIVE_NUMERIC_FIELDS:
                value = observation.get(field)
                if value is None:
                    continue
                if _finite_number(value, field) < 0:
                    raise HistoricalDataQualityError(
                        f"observation {index} {field} must not be negative"
                    )

            for field in COUNT_FIELDS:
                value = observation.get(field)
                if value is None:
                    continue
                number = _finite_number(value, field)
                if number < 0 or not number.is_integer():
                    raise HistoricalDataQualityError(
                        f"observation {index} {field} must be a "
                        "non-negative integer"
                    )

        return HistoricalDataQualityResult(
            observations=integrity.observations,
            quality_profile=profile,
            feature_available_counts=dict(sorted(availability.items())),
            observation_count=len(integrity.observations),
        )


__all__ = [
    "HISTORICAL_DATA_QUALITY_VERSION",
    "CORE_PROFILE",
    "LEGACY_BACKTEST_PROFILE",
    "QUALITY_PROFILES",
    "HistoricalDataQualityError",
    "HistoricalDataQualityResult",
    "HistoricalDataQualityValidator",
]