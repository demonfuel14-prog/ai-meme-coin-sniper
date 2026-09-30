"""Phase 7 Step 15: stored historical dataset integrity verification."""

from __future__ import annotations

from dataclasses import dataclass

from python.historical_data_identity import (
    HistoricalDatasetIdentityBuilder,
)
from python.historical_data_quality import HistoricalDataQualityResult
from python.historical_dataset_storage import StoredHistoricalDataset


HISTORICAL_DATASET_VERIFIER_VERSION = "historical_dataset_verifier_v1"


class HistoricalDatasetIntegrityError(RuntimeError):
    pass


@dataclass(frozen=True)
class HistoricalDatasetVerification:
    dataset_id: str
    content_sha256: str
    observation_count: int
    verified: bool


class HistoricalDatasetVerifier:
    version = HISTORICAL_DATASET_VERIFIER_VERSION

    def verify(
        self,
        stored: StoredHistoricalDataset,
    ) -> HistoricalDatasetVerification:
        if not isinstance(stored, StoredHistoricalDataset):
            raise TypeError("stored must be StoredHistoricalDataset")

        document = stored.document
        identity = document.get("identity")
        quality_doc = document.get("quality")
        observations = document.get("observations")

        if not isinstance(identity, dict):
            raise HistoricalDatasetIntegrityError(
                "stored identity is missing"
            )

        if not isinstance(quality_doc, dict):
            raise HistoricalDatasetIntegrityError(
                "stored quality metadata is missing"
            )

        if not isinstance(observations, list):
            raise HistoricalDatasetIntegrityError(
                "stored observations are missing"
            )

        quality = HistoricalDataQualityResult(
            observations=tuple(observations),
            quality_profile=quality_doc["profile"],
            feature_available_counts=dict(
                quality_doc["feature_available_counts"]
            ),
            observation_count=quality_doc["observation_count"],
        )

        if quality.observation_count != len(quality.observations):
            raise HistoricalDatasetIntegrityError(
                "stored observation count mismatch"
            )

        rebuilt = HistoricalDatasetIdentityBuilder().build(
            quality
        )

        checks = {
            "dataset_id": rebuilt.dataset_id,
            "content_sha256": rebuilt.content_sha256,
            "schema_version": rebuilt.schema_version,
            "quality_profile": rebuilt.quality_profile,
            "observation_count": rebuilt.observation_count,
            "first_timestamp": rebuilt.first_timestamp,
            "last_timestamp": rebuilt.last_timestamp,
        }

        for field, expected in checks.items():
            if identity.get(field) != expected:
                raise HistoricalDatasetIntegrityError(
                    f"historical dataset integrity failure: {field}"
                )

        if stored.dataset_id != rebuilt.dataset_id:
            raise HistoricalDatasetIntegrityError(
                "stored path identity does not match dataset content"
            )

        return HistoricalDatasetVerification(
            dataset_id=rebuilt.dataset_id,
            content_sha256=rebuilt.content_sha256,
            observation_count=rebuilt.observation_count,
            verified=True,
        )


__all__ = [
    "HISTORICAL_DATASET_VERIFIER_VERSION",
    "HistoricalDatasetIntegrityError",
    "HistoricalDatasetVerification",
    "HistoricalDatasetVerifier",
]