from dataclasses import asdict, is_dataclass
import json
import os
from pathlib import Path
import tempfile

from python.paper_soak_fingerprint import (
    paper_soak_fingerprint,
)


STATISTICAL_STORAGE_VERSION = (
    "statistical_storage_v1"
)


def _payload(batch):
    if is_dataclass(batch):
        return asdict(batch)

    if isinstance(batch, dict):
        return dict(batch)

    raise TypeError(
        "batch must be a dataclass or dictionary"
    )


def _validate_batch(batch):
    required = {
        "version",
        "batch_id",
        "entries",
        "fingerprint",
    }

    if not required.issubset(batch):
        raise ValueError(
            "statistical batch missing required fields"
        )

    expected = paper_soak_fingerprint(
        {
            "version":
                batch["version"],
            "entries":
                batch["entries"],
        }
    )

    if expected != batch["fingerprint"]:
        raise ValueError(
            "statistical batch fingerprint mismatch"
        )

    expected_id = (
        "stb_"
        + expected[:24]
    )

    if batch["batch_id"] != expected_id:
        raise ValueError(
            "statistical batch ID mismatch"
        )


def _unsigned(batch):
    return {
        "storage_version":
            STATISTICAL_STORAGE_VERSION,
        "batch":
            batch,
    }


def save_statistical_evidence(
    path,
    batch,
):
    path = Path(path)
    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    batch = _payload(batch)
    _validate_batch(batch)

    unsigned = _unsigned(batch)

    document = {
        **unsigned,
        "sha256":
            paper_soak_fingerprint(
                unsigned
            ),
    }

    encoded = (
        json.dumps(
            document,
            sort_keys=True,
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
        )
        + "\n"
    ).encode("utf-8")

    if path.exists():
        if path.read_bytes() == encoded:
            return path

        raise FileExistsError(
            "refusing to overwrite different "
            "statistical evidence"
        )

    descriptor, temp_name = tempfile.mkstemp(
        prefix=path.name + ".",
        suffix=".tmp",
        dir=str(path.parent),
    )

    try:
        with os.fdopen(
            descriptor,
            "wb",
        ) as handle:
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())

        os.replace(
            temp_name,
            path,
        )

    except Exception:
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass

        raise

    return path


def load_statistical_evidence(path):
    path = Path(path)

    document = json.loads(
        path.read_text(
            encoding="utf-8"
        )
    )

    if (
        document.get("storage_version")
        != STATISTICAL_STORAGE_VERSION
    ):
        raise ValueError(
            "unsupported statistical storage version"
        )

    if "batch" not in document:
        raise ValueError(
            "stored statistical batch missing"
        )

    if "sha256" not in document:
        raise ValueError(
            "stored statistical integrity hash missing"
        )

    unsigned = _unsigned(
        document["batch"]
    )

    expected = paper_soak_fingerprint(
        unsigned
    )

    if document["sha256"] != expected:
        raise ValueError(
            "statistical evidence integrity failure"
        )

    _validate_batch(
        document["batch"]
    )

    return document
