"""Phase 7 Step 9: deterministic timestamp/order validation and deduplication."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Mapping

from python.historical_data_normalizer import HistoricalNormalizationResult
from python.historical_observation_schema import (
    CANONICAL_HISTORICAL_OBSERVATION_FIELDS,
    HISTORICAL_OBSERVATION_SCHEMA_VERSION,
)

HISTORICAL_DATA_INTEGRITY_VERSION = "historical_data_integrity_v1"


class HistoricalObservationIntegrityError(ValueError):
    pass


class HistoricalTimestampError(HistoricalObservationIntegrityError):
    pass


class HistoricalDuplicateConflictError(HistoricalObservationIntegrityError):
    pass


@dataclass(frozen=True)
class HistoricalIntegrityResult:
    observations: tuple[Mapping[str, Any], ...]
    input_observation_count: int
    duplicate_count: int
    input_was_chronological: bool

    @property
    def observation_count(self) -> int:
        return len(self.observations)


def _parse_timestamp(value: Any) -> datetime:
    if not isinstance(value, str) or not value.endswith("Z"):
        raise HistoricalTimestampError(
            "timestamp must be canonical UTC ISO-8601 ending in Z"
        )

    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as exc:
        raise HistoricalTimestampError(
            f"invalid timestamp: {value!r}"
        ) from exc

    if parsed.tzinfo is None:
        raise HistoricalTimestampError("timestamp must be timezone-aware")

    return parsed.astimezone(timezone.utc)


def _identity_key(observation: Mapping[str, Any]) -> tuple[Any, ...]:
    return (
        observation["schema_version"],
        observation["chain_id"],
        observation["address"],
        observation["pair_address"],
        observation["timestamp"],
        observation["source_provider"],
    )


def _content_without_collection_provenance(
    observation: Mapping[str, Any],
) -> dict[str, Any]:
    return {
        key: value
        for key, value in observation.items()
        if key not in {"source_reference", "collected_at"}
    }


class HistoricalObservationIntegrity:
    version = HISTORICAL_DATA_INTEGRITY_VERSION

    def process(
        self,
        normalized: HistoricalNormalizationResult,
    ) -> HistoricalIntegrityResult:
        if not isinstance(normalized, HistoricalNormalizationResult):
            raise TypeError(
                "normalized must be HistoricalNormalizationResult"
            )

        seen: dict[tuple[Any, ...], Mapping[str, Any]] = {}
        accepted: list[Mapping[str, Any]] = []
        input_times: list[datetime] = []
        duplicate_count = 0

        for observation in normalized.observations:
            if not isinstance(observation, Mapping):
                raise HistoricalObservationIntegrityError(
                    "observation must be a mapping"
                )

            if tuple(observation.keys()) != (
                CANONICAL_HISTORICAL_OBSERVATION_FIELDS
            ):
                raise HistoricalObservationIntegrityError(
                    "canonical observation field order/schema drift detected"
                )

            if observation["schema_version"] != (
                HISTORICAL_OBSERVATION_SCHEMA_VERSION
            ):
                raise HistoricalObservationIntegrityError(
                    "unsupported historical observation schema version"
                )

            timestamp = _parse_timestamp(observation["timestamp"])
            input_times.append(timestamp)

            key = _identity_key(observation)

            if key in seen:
                previous = seen[key]

                if (
                    _content_without_collection_provenance(previous)
                    != _content_without_collection_provenance(observation)
                ):
                    raise HistoricalDuplicateConflictError(
                        "conflicting duplicate historical observation "
                        f"for identity {key!r}"
                    )

                duplicate_count += 1
                continue

            copied = dict(observation)
            seen[key] = copied
            accepted.append(copied)

        input_was_chronological = all(
            left <= right
            for left, right in zip(
                input_times,
                input_times[1:],
            )
        )

        accepted.sort(
            key=lambda item: (
                _parse_timestamp(item["timestamp"]),
                str(item["chain_id"]),
                str(item["address"]),
                str(item["pair_address"]),
                str(item["source_provider"]),
            )
        )

        return HistoricalIntegrityResult(
            observations=tuple(accepted),
            input_observation_count=len(normalized.observations),
            duplicate_count=duplicate_count,
            input_was_chronological=input_was_chronological,
        )


__all__ = [
    "HISTORICAL_DATA_INTEGRITY_VERSION",
    "HistoricalObservationIntegrityError",
    "HistoricalTimestampError",
    "HistoricalDuplicateConflictError",
    "HistoricalIntegrityResult",
    "HistoricalObservationIntegrity",
]