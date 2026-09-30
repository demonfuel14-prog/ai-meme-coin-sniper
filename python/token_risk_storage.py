from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import tempfile

TOKEN_RISK_STORAGE_VERSION = "token_risk_storage_v1"


class TokenRiskStorageError(ValueError):
    pass


def _canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


class TokenRiskEvidenceStore:
    def __init__(self, root):
        self.root = Path(root)

    def save(self, batch):
        self.root.mkdir(parents=True, exist_ok=True)

        document = {
            "storage_version": TOKEN_RISK_STORAGE_VERSION,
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

            raise TokenRiskStorageError(
                "refusing to overwrite different token-risk evidence"
            )

        fd, temporary = tempfile.mkstemp(
            prefix=".token-risk-",
            suffix=".tmp",
            dir=self.root,
        )

        temporary = Path(temporary)

        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(encoded)
                handle.flush()
                os.fsync(handle.fileno())

            os.replace(temporary, path)
        finally:
            if temporary.exists():
                temporary.unlink()

        return path

    def load(self, batch_id):
        path = self.root / f"{batch_id}.json"

        try:
            document = json.loads(
                path.read_text(encoding="utf-8")
            )
        except Exception as exc:
            raise TokenRiskStorageError(
                "could not read token-risk evidence"
            ) from exc

        if document.get("storage_version") != TOKEN_RISK_STORAGE_VERSION:
            raise TokenRiskStorageError("storage version mismatch")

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
            raise TokenRiskStorageError(
                "token-risk evidence integrity failure"
            )

        if document["batch"]["batch_id"] != batch_id:
            raise TokenRiskStorageError("batch identity mismatch")

        return document
