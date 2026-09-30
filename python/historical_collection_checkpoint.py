"""Phase 7 Step 16: durable historical collection checkpoints."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import tempfile
from typing import Any, Mapping

from python.historical_data_source import HistoricalDataRequest

HISTORICAL_COLLECTION_CHECKPOINT_VERSION = (
    "historical_collection_checkpoint_v1"
)


class HistoricalCollectionCheckpointError(RuntimeError):
    pass


@dataclass(frozen=True)
class HistoricalCollectionCheckpoint:
    checkpoint_version: str
    provider_name: str
    adapter_version: str
    request: Mapping[str, Any]
    next_cursor: str | None
    pages_completed: int
    records_collected: int
    completed: bool


class HistoricalCollectionCheckpointStore:
    version = HISTORICAL_COLLECTION_CHECKPOINT_VERSION

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def save(
        self,
        *,
        provider_name: str,
        adapter_version: str,
        request: HistoricalDataRequest,
        next_cursor: str | None,
        pages_completed: int,
        records_collected: int,
        completed: bool,
    ) -> HistoricalCollectionCheckpoint:
        if pages_completed < 0 or records_collected < 0:
            raise HistoricalCollectionCheckpointError(
                "checkpoint counts must not be negative"
            )

        checkpoint = HistoricalCollectionCheckpoint(
            checkpoint_version=self.version,
            provider_name=provider_name,
            adapter_version=adapter_version,
            request=asdict(request),
            next_cursor=next_cursor,
            pages_completed=pages_completed,
            records_collected=records_collected,
            completed=completed,
        )

        encoded = (
            json.dumps(
                asdict(checkpoint),
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            )
            + "\n"
        ).encode("utf-8")

        self.path.parent.mkdir(parents=True, exist_ok=True)

        fd, raw_temp = tempfile.mkstemp(
            prefix=f".{self.path.name}.",
            suffix=".tmp",
            dir=self.path.parent,
        )

        temp = Path(raw_temp)

        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(encoded)
                handle.flush()
                os.fsync(handle.fileno())

            os.replace(temp, self.path)

        finally:
            if temp.exists():
                temp.unlink()

        return checkpoint

    def load(
        self,
        expected_request: HistoricalDataRequest,
        *,
        provider_name: str,
        adapter_version: str,
    ) -> HistoricalCollectionCheckpoint | None:
        if not self.path.exists():
            return None

        try:
            payload = json.loads(
                self.path.read_text(encoding="utf-8")
            )
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise HistoricalCollectionCheckpointError(
                "collection checkpoint is corrupt"
            ) from exc

        if payload.get("checkpoint_version") != self.version:
            raise HistoricalCollectionCheckpointError(
                "unsupported checkpoint version"
            )

        if payload.get("provider_name") != provider_name:
            raise HistoricalCollectionCheckpointError(
                "checkpoint provider mismatch"
            )

        if payload.get("adapter_version") != adapter_version:
            raise HistoricalCollectionCheckpointError(
                "checkpoint adapter mismatch"
            )

        if payload.get("request") != asdict(expected_request):
            raise HistoricalCollectionCheckpointError(
                "checkpoint request mismatch"
            )

        return HistoricalCollectionCheckpoint(**payload)

    def clear(self) -> None:
        if self.path.exists():
            self.path.unlink()


__all__ = [
    "HISTORICAL_COLLECTION_CHECKPOINT_VERSION",
    "HistoricalCollectionCheckpointError",
    "HistoricalCollectionCheckpoint",
    "HistoricalCollectionCheckpointStore",
]