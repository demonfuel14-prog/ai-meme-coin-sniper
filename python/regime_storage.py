from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import tempfile

REGIME_STORAGE_VERSION = "market_regime_storage_v1"


class RegimeStorageError(ValueError):
    pass


def _canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


class RegimeEvidenceStore:
    def __init__(self, root):
        self.root = Path(root)

    def save(self, batch):
        self.root.mkdir(
            parents=True,
            exist_ok=True,
        )

        document = {
            "storage_version": REGIME_STORAGE_VERSION,
            "batch": asdict(batch),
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

            raise RegimeStorageError(
                "refusing to overwrite different regime evidence"
            )

        fd, temporary = tempfile.mkstemp(
            prefix=".regime-",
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

    def load(self, batch_id):
        path = self.root / f"{batch_id}.json"

        try:
            document = json.loads(
                path.read_text(encoding="utf-8")
            )
        except Exception as exc:
            raise RegimeStorageError(
                "could not read regime evidence"
            ) from exc

        if document.get("storage_version") != REGIME_STORAGE_VERSION:
            raise RegimeStorageError(
                "regime storage version mismatch"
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
            raise RegimeStorageError(
                "regime evidence integrity failure"
            )

        if document["batch"]["batch_id"] != batch_id:
            raise RegimeStorageError(
                "regime batch identity mismatch"
            )

        return document
