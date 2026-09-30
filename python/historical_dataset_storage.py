"""Phase 7 Step 12: durable atomic historical dataset storage."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import tempfile
from typing import Any, Mapping

from python.historical_data_identity import (
    HistoricalDatasetIdentity,
    HistoricalDatasetIdentityBuilder,
)
from python.historical_data_quality import HistoricalDataQualityResult

HISTORICAL_DATASET_STORAGE_VERSION = "historical_dataset_storage_v1"


class HistoricalDatasetStorageError(RuntimeError):
    pass


@dataclass(frozen=True)
class StoredHistoricalDataset:
    storage_version: str
    dataset_id: str
    path: Path
    document: Mapping[str, Any]


class HistoricalDatasetStore:
    version = HISTORICAL_DATASET_STORAGE_VERSION

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)

    def _path(self, dataset_id: str) -> Path:
        if (
            not isinstance(dataset_id, str)
            or not dataset_id.startswith("hds_")
            or not dataset_id[4:].isalnum()
        ):
            raise HistoricalDatasetStorageError(
                "invalid historical dataset_id"
            )

        return self.root / f"{dataset_id}.json"

    @staticmethod
    def _encode(document: Mapping[str, Any]) -> bytes:
        try:
            text = json.dumps(
                document,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
                allow_nan=False,
            )
        except (TypeError, ValueError) as exc:
            raise HistoricalDatasetStorageError(
                "dataset document is not deterministically serializable"
            ) from exc

        return (text + "\n").encode("utf-8")

    def save(
        self,
        quality: HistoricalDataQualityResult,
        identity: HistoricalDatasetIdentity,
    ) -> StoredHistoricalDataset:
        if not isinstance(quality, HistoricalDataQualityResult):
            raise TypeError(
                "quality must be HistoricalDataQualityResult"
            )

        if not isinstance(identity, HistoricalDatasetIdentity):
            raise TypeError(
                "identity must be HistoricalDatasetIdentity"
            )

        rebuilt = HistoricalDatasetIdentityBuilder().build(quality)

        if rebuilt != identity:
            raise HistoricalDatasetStorageError(
                "dataset identity does not match dataset content"
            )

        document = {
            "storage_version": self.version,
            "identity": asdict(identity),
            "observations": list(quality.observations),
            "quality": {
                "profile": quality.quality_profile,
                "feature_available_counts": dict(
                    quality.feature_available_counts
                ),
                "observation_count": quality.observation_count,
            },
        }

        encoded = self._encode(document)

        self.root.mkdir(parents=True, exist_ok=True)
        destination = self._path(identity.dataset_id)

        if destination.exists():
            existing = destination.read_bytes()

            if existing != encoded:
                raise HistoricalDatasetStorageError(
                    "refusing to overwrite existing dataset with "
                    "different content"
                )

            return StoredHistoricalDataset(
                storage_version=self.version,
                dataset_id=identity.dataset_id,
                path=destination,
                document=document,
            )

        temp_path: Path | None = None

        try:
            fd, raw_temp = tempfile.mkstemp(
                prefix=f".{identity.dataset_id}.",
                suffix=".tmp",
                dir=self.root,
            )

            temp_path = Path(raw_temp)

            with os.fdopen(fd, "wb") as handle:
                handle.write(encoded)
                handle.flush()
                os.fsync(handle.fileno())

            os.replace(temp_path, destination)
            temp_path = None

        finally:
            if temp_path is not None and temp_path.exists():
                temp_path.unlink()

        if destination.read_bytes() != encoded:
            raise HistoricalDatasetStorageError(
                "dataset read-back verification failed"
            )

        return StoredHistoricalDataset(
            storage_version=self.version,
            dataset_id=identity.dataset_id,
            path=destination,
            document=document,
        )

    def load(self, dataset_id: str) -> StoredHistoricalDataset:
        path = self._path(dataset_id)

        if not path.is_file():
            raise HistoricalDatasetStorageError(
                f"historical dataset not found: {dataset_id}"
            )

        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise HistoricalDatasetStorageError(
                "historical dataset could not be read"
            ) from exc

        if not isinstance(document, dict):
            raise HistoricalDatasetStorageError(
                "historical dataset root must be an object"
            )

        if document.get("storage_version") != self.version:
            raise HistoricalDatasetStorageError(
                "unsupported historical storage version"
            )

        identity = document.get("identity")

        if not isinstance(identity, dict):
            raise HistoricalDatasetStorageError(
                "historical dataset identity is missing"
            )

        if identity.get("dataset_id") != dataset_id:
            raise HistoricalDatasetStorageError(
                "stored dataset ID does not match requested dataset"
            )

        observations = document.get("observations")

        if not isinstance(observations, list):
            raise HistoricalDatasetStorageError(
                "historical observations are missing"
            )

        return StoredHistoricalDataset(
            storage_version=self.version,
            dataset_id=dataset_id,
            path=path,
            document=document,
        )


__all__ = [
    "HISTORICAL_DATASET_STORAGE_VERSION",
    "HistoricalDatasetStorageError",
    "StoredHistoricalDataset",
    "HistoricalDatasetStore",
]