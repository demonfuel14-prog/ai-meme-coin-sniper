from dataclasses import asdict, is_dataclass
import json
import os
from pathlib import Path
import tempfile

from python.paper_soak_fingerprint import (
    paper_soak_fingerprint,
)


PAPER_SOAK_STORAGE_VERSION = "paper_soak_storage_v1"


def _batch_payload(batch):
    if is_dataclass(batch):
        return asdict(batch)

    if isinstance(batch, dict):
        return dict(batch)

    raise TypeError(
        "batch must be a dataclass or dictionary"
    )


def _unsigned_document(batch_payload):
    return {
        "storage_version": PAPER_SOAK_STORAGE_VERSION,
        "batch": batch_payload,
    }


def _document_bytes(document):
    return (
        json.dumps(
            document,
            sort_keys=True,
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
        )
        + "\n"
    ).encode("utf-8")


def _validate_batch_payload(batch):
    required = {
        "version",
        "batch_id",
        "entries",
        "fingerprint",
    }

    if not required.issubset(batch):
        raise ValueError(
            "stored batch is missing required fields"
        )

    expected = paper_soak_fingerprint(
        {
            "version": batch["version"],
            "entries": batch["entries"],
        }
    )

    if expected != batch["fingerprint"]:
        raise ValueError(
            "stored batch fingerprint mismatch"
        )

    expected_id = "psb_" + expected[:24]

    if batch["batch_id"] != expected_id:
        raise ValueError(
            "stored batch ID mismatch"
        )


def save_paper_soak_batch(path, batch):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    batch_payload = _batch_payload(batch)
    _validate_batch_payload(batch_payload)

    unsigned = _unsigned_document(batch_payload)

    document = {
        **unsigned,
        "sha256": paper_soak_fingerprint(unsigned),
    }

    encoded = _document_bytes(document)

    if path.exists():
        if path.read_bytes() == encoded:
            return path

        raise FileExistsError(
            "refusing to overwrite different paper soak evidence"
        )

    descriptor, temp_name = tempfile.mkstemp(
        prefix=path.name + ".",
        suffix=".tmp",
        dir=str(path.parent),
    )

    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())

        os.replace(temp_name, path)

    except Exception:
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass

        raise

    return path


def load_paper_soak_batch(path):
    path = Path(path)

    document = json.loads(
        path.read_text(encoding="utf-8")
    )

    if document.get("storage_version") != PAPER_SOAK_STORAGE_VERSION:
        raise ValueError(
            "unsupported paper soak storage version"
        )

    if "batch" not in document:
        raise ValueError("stored batch missing")

    if "sha256" not in document:
        raise ValueError(
            "stored integrity hash missing"
        )

    unsigned = _unsigned_document(
        document["batch"]
    )

    expected = paper_soak_fingerprint(unsigned)

    if document["sha256"] != expected:
        raise ValueError(
            "paper soak evidence integrity failure"
        )

    _validate_batch_payload(
        document["batch"]
    )

    return document
