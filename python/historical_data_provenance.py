"""Phase 7 Step 14: deterministic historical dataset provenance."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
from typing import Any, Mapping

from python.historical_data_builder import HistoricalDatasetBuildResult

HISTORICAL_DATA_PROVENANCE_VERSION = "historical_data_provenance_v1"


@dataclass(frozen=True)
class HistoricalDatasetProvenance:
    provenance_version: str
    dataset_id: str
    content_sha256: str
    schema_version: str
    quality_profile: str
    observation_count: int
    first_timestamp: str
    last_timestamp: str
    source_providers: tuple[str, ...]
    source_references: tuple[str, ...]
    first_collected_at: str
    last_collected_at: str
    feature_available_counts: Mapping[str, int]
    selection: Mapping[str, Any]
    provenance_sha256: str


def _encode(value: Any) -> bytes:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


class HistoricalDatasetProvenanceBuilder:
    version = HISTORICAL_DATA_PROVENANCE_VERSION

    def build(
        self,
        dataset: HistoricalDatasetBuildResult,
    ) -> HistoricalDatasetProvenance:
        if not isinstance(dataset, HistoricalDatasetBuildResult):
            raise TypeError(
                "dataset must be HistoricalDatasetBuildResult"
            )

        observations = dataset.quality.observations

        providers = tuple(sorted({
            str(x["source_provider"])
            for x in observations
            if x.get("source_provider")
        }))

        references = tuple(sorted({
            str(x["source_reference"])
            for x in observations
            if x.get("source_reference")
        }))

        collected = sorted(
            str(x["collected_at"])
            for x in observations
            if x.get("collected_at")
        )

        if not collected:
            raise ValueError(
                "dataset provenance requires collected_at evidence"
            )

        selection = asdict(dataset.selection)

        base = {
            "provenance_version": self.version,
            "dataset_id": dataset.identity.dataset_id,
            "content_sha256": dataset.identity.content_sha256,
            "schema_version": dataset.identity.schema_version,
            "quality_profile": dataset.quality.quality_profile,
            "observation_count": dataset.identity.observation_count,
            "first_timestamp": dataset.identity.first_timestamp,
            "last_timestamp": dataset.identity.last_timestamp,
            "source_providers": providers,
            "source_references": references,
            "first_collected_at": collected[0],
            "last_collected_at": collected[-1],
            "feature_available_counts": dict(
                sorted(
                    dataset.quality.feature_available_counts.items()
                )
            ),
            "selection": selection,
        }

        digest = hashlib.sha256(_encode(base)).hexdigest()

        return HistoricalDatasetProvenance(
            **base,
            provenance_sha256=digest,
        )


__all__ = [
    "HISTORICAL_DATA_PROVENANCE_VERSION",
    "HistoricalDatasetProvenance",
    "HistoricalDatasetProvenanceBuilder",
]