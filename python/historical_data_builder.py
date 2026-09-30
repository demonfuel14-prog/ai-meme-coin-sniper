"""Phase 7 Step 13: deterministic historical dataset builder."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from python.historical_data_identity import (
    HistoricalDatasetIdentity,
    HistoricalDatasetIdentityBuilder,
)
from python.historical_data_integrity import HistoricalIntegrityResult
from python.historical_data_quality import (
    HistoricalDataQualityResult,
    HistoricalDataQualityValidator,
)

HISTORICAL_DATASET_BUILDER_VERSION = "historical_dataset_builder_v1"


class HistoricalDatasetBuildError(ValueError):
    pass


@dataclass(frozen=True)
class HistoricalDatasetSelection:
    chain_id: str
    token_address: str
    pair_address: str
    start_timestamp: str | None = None
    end_timestamp: str | None = None


@dataclass(frozen=True)
class HistoricalDatasetBuildResult:
    builder_version: str
    selection: HistoricalDatasetSelection
    quality: HistoricalDataQualityResult
    identity: HistoricalDatasetIdentity


def _timestamp(value: str | None) -> datetime | None:
    if value is None:
        return None

    if not isinstance(value, str) or not value.endswith("Z"):
        raise HistoricalDatasetBuildError(
            "dataset time bounds must be canonical UTC timestamps ending in Z"
        )

    try:
        return datetime.fromisoformat(
            value[:-1] + "+00:00"
        ).astimezone(timezone.utc)
    except ValueError as exc:
        raise HistoricalDatasetBuildError(
            f"invalid dataset timestamp: {value!r}"
        ) from exc


class HistoricalDatasetBuilder:
    version = HISTORICAL_DATASET_BUILDER_VERSION

    def build(
        self,
        source: HistoricalDataQualityResult,
        selection: HistoricalDatasetSelection,
    ) -> HistoricalDatasetBuildResult:
        if not isinstance(source, HistoricalDataQualityResult):
            raise TypeError("source must be HistoricalDataQualityResult")

        if not isinstance(selection, HistoricalDatasetSelection):
            raise TypeError("selection must be HistoricalDatasetSelection")

        start = _timestamp(selection.start_timestamp)
        end = _timestamp(selection.end_timestamp)

        if start is not None and end is not None and start > end:
            raise HistoricalDatasetBuildError(
                "start_timestamp must not be after end_timestamp"
            )

        selected = []

        for observation in source.observations:
            if observation["chain_id"] != selection.chain_id:
                continue
            if observation["address"] != selection.token_address:
                continue
            if observation["pair_address"] != selection.pair_address:
                continue

            observed_at = _timestamp(observation["timestamp"])

            if start is not None and observed_at < start:
                continue
            if end is not None and observed_at > end:
                continue

            selected.append(dict(observation))

        if not selected:
            raise HistoricalDatasetBuildError(
                "dataset selection produced zero observations"
            )

        integrity = HistoricalIntegrityResult(
            observations=tuple(selected),
            input_observation_count=len(selected),
            duplicate_count=0,
            input_was_chronological=True,
        )

        quality = HistoricalDataQualityValidator().validate(
            integrity,
            profile=source.quality_profile,
        )

        identity = HistoricalDatasetIdentityBuilder().build(
            quality
        )

        return HistoricalDatasetBuildResult(
            builder_version=self.version,
            selection=selection,
            quality=quality,
            identity=identity,
        )


__all__ = [
    "HISTORICAL_DATASET_BUILDER_VERSION",
    "HistoricalDatasetBuildError",
    "HistoricalDatasetSelection",
    "HistoricalDatasetBuildResult",
    "HistoricalDatasetBuilder",
]