from dataclasses import asdict
from dataclasses import is_dataclass
from pathlib import Path
import hashlib
import json
import os
import tempfile


STRESS_STORAGE_VERSION = (
    "stress_storage_v1"
)


def _normalize(
    value,
):
    if is_dataclass(value):
        return {
            key: _normalize(item)
            for key, item
            in asdict(value).items()
        }

    if isinstance(
        value,
        dict,
    ):
        return {
            str(key): _normalize(item)
            for key, item
            in value.items()
        }

    if isinstance(
        value,
        (list, tuple),
    ):
        return [
            _normalize(item)
            for item in value
        ]

    return value


def _canonical(
    value,
) -> bytes:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode()


def build_stress_document(
    batch,
) -> dict:
    normalized = _normalize(
        batch
    )

    digest = hashlib.sha256(
        _canonical(
            normalized
        )
    ).hexdigest()

    return {
        "storage_version":
            STRESS_STORAGE_VERSION,
        "batch":
            normalized,
        "storage_sha256":
            digest,
    }


def save_stress_document(
    path,
    batch,
) -> Path:
    path = Path(
        path
    )

    document = build_stress_document(
        batch
    )

    data = json.dumps(
        document,
        indent=2,
        sort_keys=True,
        allow_nan=False,
    ) + "\n"

    if path.exists():
        existing = path.read_text(
            encoding="utf-8"
        )

        if existing == data:
            return path

        raise ValueError(
            "refusing to overwrite "
            "different stress evidence"
        )

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    descriptor, temporary = (
        tempfile.mkstemp(
            prefix=(
                path.name + "."
            ),
            suffix=".tmp",
            dir=path.parent,
        )
    )

    try:
        with os.fdopen(
            descriptor,
            "w",
            encoding="utf-8",
            newline="\n",
        ) as handle:
            handle.write(
                data
            )

            handle.flush()

            os.fsync(
                handle.fileno()
            )

        os.replace(
            temporary,
            path,
        )

    finally:
        if os.path.exists(
            temporary
        ):
            os.unlink(
                temporary
            )

    return path


def load_stress_document(
    path,
) -> dict:
    document = json.loads(
        Path(path).read_text(
            encoding="utf-8"
        )
    )

    if (
        document.get(
            "storage_version"
        )
        != STRESS_STORAGE_VERSION
    ):
        raise ValueError(
            "unsupported stress storage version"
        )

    batch = document.get(
        "batch"
    )

    expected = hashlib.sha256(
        _canonical(
            batch
        )
    ).hexdigest()

    if (
        document.get(
            "storage_sha256"
        )
        != expected
    ):
        raise ValueError(
            "stress evidence integrity failure"
        )

    return document
