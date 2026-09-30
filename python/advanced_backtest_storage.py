from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import tempfile

from python.advanced_backtest_batch import BacktestBatchResult

ADVANCED_BACKTEST_STORAGE_VERSION = "advanced_backtest_storage_v1"


class AdvancedBacktestStorageError(ValueError):
    pass


def _canonical(value) -> bytes:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


class AdvancedBacktestResultStore:
    def __init__(self, root):
        self.root = Path(root)

    def save(self, batch: BacktestBatchResult) -> Path:
        self.root.mkdir(
            parents=True,
            exist_ok=True,
        )

        batch_document = asdict(batch)

        document = {
            "storage_version": ADVANCED_BACKTEST_STORAGE_VERSION,
            "batch": batch_document,
        }

        document["storage_sha256"] = hashlib.sha256(
            _canonical(document)
        ).hexdigest()

        encoded = (
            json.dumps(
                document,
                sort_keys=True,
                indent=2,
                allow_nan=False,
            )
            + "\n"
        ).encode("utf-8")

        path = self.root / f"{batch.batch_id}.json"

        if path.exists():
            if path.read_bytes() == encoded:
                return path
            raise AdvancedBacktestStorageError(
                "refusing to overwrite different batch evidence"
            )

        fd, temporary = tempfile.mkstemp(
            prefix=".advanced-backtest-",
            suffix=".tmp",
            dir=self.root,
        )

        temporary_path = Path(temporary)

        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(encoded)
                handle.flush()
                os.fsync(handle.fileno())

            os.replace(
                temporary_path,
                path,
            )
        finally:
            if temporary_path.exists():
                temporary_path.unlink()

        return path

    def load(self, batch_id: str) -> dict:
        path = self.root / f"{batch_id}.json"

        try:
            document = json.loads(
                path.read_text(encoding="utf-8")
            )
        except Exception as exc:
            raise AdvancedBacktestStorageError(
                "could not read batch evidence"
            ) from exc

        if document.get("storage_version") != ADVANCED_BACKTEST_STORAGE_VERSION:
            raise AdvancedBacktestStorageError(
                "storage version mismatch"
            )

        expected = document.get("storage_sha256")

        unsigned = {
            key: value
            for key, value in document.items()
            if key != "storage_sha256"
        }

        actual = hashlib.sha256(
            _canonical(unsigned)
        ).hexdigest()

        if expected != actual:
            raise AdvancedBacktestStorageError(
                "batch evidence integrity failure"
            )

        batch = document.get("batch")

        if not isinstance(batch, dict):
            raise AdvancedBacktestStorageError(
                "batch document missing"
            )

        if batch.get("batch_id") != batch_id:
            raise AdvancedBacktestStorageError(
                "batch identity mismatch"
            )

        return document