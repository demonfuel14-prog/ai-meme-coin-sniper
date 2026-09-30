"""Production-paper epoch identity and lineage metadata.

Phase 15 safety boundary:
- simulation only;
- no wallet authority;
- no live-order authority;
- fresh epochs begin at exactly $1,000 simulated;
- historical evidence is preserved through archives;
- held-out validation receives a fresh namespace;
- automatic Champion promotion remains disabled.
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from typing import Any


EPOCH_LINEAGE_SCHEMA_VERSION = (
    "production_paper_epoch_lineage_v1"
)

EPOCH_LINEAGE_FILENAME = (
    "production_paper_epoch.json"
)

PRODUCTION_PAPER_ENVIRONMENT = (
    "railway_production_paper"
)

PRODUCTION_PAPER_MODE = "simulation_only"

PRODUCTION_PAPER_STARTING_BALANCE_USD = 1_000.0

HISTORICAL_EVIDENCE_POLICY = "archive_preserve"

AUTOMATIC_CHAMPION_PROMOTION_ALLOWED = False

_EPOCH_ID_RE = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$"
)

_GIT_REVISION_RE = re.compile(
    r"^[0-9a-f]{7,64}$"
)

_SHA256_RE = re.compile(
    r"^[0-9a-f]{64}$"
)

_REQUIRED_TOP_LEVEL_KEYS = {
    "schema_version",
    "epoch_id",
    "created_at",
    "environment",
    "mode",
    "starting_balance_usd",
    "code_revision",
    "validation_run_id",
    "historical_evidence_policy",
    "automatic_champion_promotion_allowed",
    "evidence_scope",
    "predecessor",
}

_REQUIRED_EVIDENCE_SCOPE_KEYS = {
    "paper_account_epoch_id",
    "daily_limits_epoch_id",
    "execution_quality_epoch_id",
    "champion_challenger_epoch_id",
    "held_out_validation_run_id",
}

_REQUIRED_PREDECESSOR_KEYS = {
    "epoch_id",
    "archive_relative_path",
    "manifest_sha256",
}


class ProductionPaperEpochLineageError(
    ValueError
):
    """Raised when epoch lineage fails validation."""


def _validate_identifier(
    value: str,
    *,
    field_name: str,
) -> str:
    if not isinstance(value, str):
        raise ProductionPaperEpochLineageError(
            f"{field_name} must be a string"
        )

    if not _EPOCH_ID_RE.fullmatch(value):
        raise ProductionPaperEpochLineageError(
            f"{field_name} contains unsafe characters"
        )

    return value


def validate_epoch_id(
    epoch_id: str,
) -> str:
    """Validate one production-paper epoch identifier."""

    return _validate_identifier(
        epoch_id,
        field_name="epoch_id",
    )


def validate_validation_run_id(
    validation_run_id: str,
) -> str:
    """Validate one held-out validation namespace."""

    return _validate_identifier(
        validation_run_id,
        field_name="validation_run_id",
    )


def _validate_created_at(
    created_at: str,
) -> str:
    if not isinstance(created_at, str):
        raise ProductionPaperEpochLineageError(
            "created_at must be a string"
        )

    try:
        parsed = datetime.fromisoformat(
            created_at.replace(
                "Z",
                "+00:00",
            )
        )
    except ValueError as exc:
        raise ProductionPaperEpochLineageError(
            "created_at must be valid ISO-8601"
        ) from exc

    if parsed.tzinfo is None:
        raise ProductionPaperEpochLineageError(
            "created_at must be timezone-aware"
        )

    return created_at


def _validate_code_revision(
    code_revision: str,
) -> str:
    if (
        not isinstance(code_revision, str)
        or not _GIT_REVISION_RE.fullmatch(
            code_revision
        )
    ):
        raise ProductionPaperEpochLineageError(
            "code_revision must be a 7-64 "
            "character lowercase hexadecimal "
            "Git revision"
        )

    return code_revision


def _validate_sha256(
    value: str,
    *,
    field_name: str,
) -> str:
    if (
        not isinstance(value, str)
        or not _SHA256_RE.fullmatch(value)
    ):
        raise ProductionPaperEpochLineageError(
            f"{field_name} must be a lowercase "
            "64-character SHA-256 digest"
        )

    return value


def _validate_archive_relative_path(
    value: str,
) -> str:
    if not isinstance(value, str):
        raise ProductionPaperEpochLineageError(
            "archive_relative_path must be a string"
        )

    path = Path(value)

    if path.is_absolute():
        raise ProductionPaperEpochLineageError(
            "archive_relative_path must be relative"
        )

    if ".." in path.parts:
        raise ProductionPaperEpochLineageError(
            "archive_relative_path cannot escape "
            "the archive root"
        )

    normalized = path.as_posix()

    required_prefix = (
        "backups/production_paper_epochs/"
    )

    if not normalized.startswith(
        required_prefix
    ):
        raise ProductionPaperEpochLineageError(
            "archive_relative_path must be inside "
            "backups/production_paper_epochs"
        )

    return normalized


def generate_epoch_id(
    created_at: datetime | None = None,
) -> str:
    """Generate a UTC production-paper epoch ID."""

    if created_at is None:
        created_at = datetime.now(
            timezone.utc
        )

    if created_at.tzinfo is None:
        raise ProductionPaperEpochLineageError(
            "Epoch timestamp must be timezone-aware"
        )

    utc_time = created_at.astimezone(
        timezone.utc
    )

    epoch_id = (
        "production_paper_"
        + utc_time.strftime(
            "%Y%m%dT%H%M%SZ"
        )
    )

    return validate_epoch_id(epoch_id)


def default_validation_run_id(
    epoch_id: str,
) -> str:
    """Create a validation namespace owned by one epoch."""

    validate_epoch_id(epoch_id)

    return validate_validation_run_id(
        f"{epoch_id}_validation_1"
    )


def build_epoch_lineage(
    *,
    epoch_id: str,
    created_at: str,
    code_revision: str,
    validation_run_id: str | None = None,
    predecessor_epoch_id: str | None = None,
    predecessor_archive_relative_path: (
        str | None
    ) = None,
    predecessor_manifest_sha256: (
        str | None
    ) = None,
) -> dict[str, Any]:
    """Build validated metadata for one fresh paper epoch."""

    epoch_id = validate_epoch_id(epoch_id)

    _validate_created_at(created_at)
    _validate_code_revision(code_revision)

    if validation_run_id is None:
        validation_run_id = (
            default_validation_run_id(
                epoch_id
            )
        )
    else:
        validate_validation_run_id(
            validation_run_id
        )

    predecessor_values = (
        predecessor_epoch_id,
        predecessor_archive_relative_path,
        predecessor_manifest_sha256,
    )

    supplied = [
        value is not None
        for value in predecessor_values
    ]

    if any(supplied) and not all(supplied):
        raise ProductionPaperEpochLineageError(
            "Predecessor lineage must provide "
            "epoch ID, archive path, and manifest "
            "SHA-256 together"
        )

    predecessor = None

    if all(supplied):
        predecessor_epoch_id = (
            validate_epoch_id(
                predecessor_epoch_id
            )
        )

        if predecessor_epoch_id == epoch_id:
            raise ProductionPaperEpochLineageError(
                "An epoch cannot be its own predecessor"
            )

        predecessor_archive_relative_path = (
            _validate_archive_relative_path(
                predecessor_archive_relative_path
            )
        )

        predecessor_manifest_sha256 = (
            _validate_sha256(
                predecessor_manifest_sha256,
                field_name=(
                    "predecessor_manifest_sha256"
                ),
            )
        )

        predecessor = {
            "epoch_id": predecessor_epoch_id,
            "archive_relative_path": (
                predecessor_archive_relative_path
            ),
            "manifest_sha256": (
                predecessor_manifest_sha256
            ),
        }

    metadata = {
        "schema_version": (
            EPOCH_LINEAGE_SCHEMA_VERSION
        ),
        "epoch_id": epoch_id,
        "created_at": created_at,
        "environment": (
            PRODUCTION_PAPER_ENVIRONMENT
        ),
        "mode": PRODUCTION_PAPER_MODE,
        "starting_balance_usd": (
            PRODUCTION_PAPER_STARTING_BALANCE_USD
        ),
        "code_revision": code_revision,
        "validation_run_id": validation_run_id,
        "historical_evidence_policy": (
            HISTORICAL_EVIDENCE_POLICY
        ),
        "automatic_champion_promotion_allowed": (
            AUTOMATIC_CHAMPION_PROMOTION_ALLOWED
        ),
        "evidence_scope": {
            "paper_account_epoch_id": epoch_id,
            "daily_limits_epoch_id": epoch_id,
            "execution_quality_epoch_id": epoch_id,
            "champion_challenger_epoch_id": (
                epoch_id
            ),
            "held_out_validation_run_id": (
                validation_run_id
            ),
        },
        "predecessor": predecessor,
    }

    validate_epoch_lineage(metadata)

    return metadata


def validate_epoch_lineage(
    metadata: dict[str, Any],
) -> dict[str, Any]:
    """Fail closed unless lineage satisfies the contract."""

    if not isinstance(metadata, dict):
        raise ProductionPaperEpochLineageError(
            "Epoch lineage must be a dictionary"
        )

    if set(metadata) != _REQUIRED_TOP_LEVEL_KEYS:
        raise ProductionPaperEpochLineageError(
            "Epoch lineage contains missing or "
            "unexpected top-level fields"
        )

    if (
        metadata["schema_version"]
        != EPOCH_LINEAGE_SCHEMA_VERSION
    ):
        raise ProductionPaperEpochLineageError(
            "Unsupported epoch lineage schema"
        )

    epoch_id = validate_epoch_id(
        metadata["epoch_id"]
    )

    _validate_created_at(
        metadata["created_at"]
    )

    if (
        metadata["environment"]
        != PRODUCTION_PAPER_ENVIRONMENT
    ):
        raise ProductionPaperEpochLineageError(
            "Epoch environment is not the protected "
            "Railway production-paper environment"
        )

    if (
        metadata["mode"]
        != PRODUCTION_PAPER_MODE
    ):
        raise ProductionPaperEpochLineageError(
            "Epoch mode must remain simulation_only"
        )

    if (
        metadata["starting_balance_usd"]
        != PRODUCTION_PAPER_STARTING_BALANCE_USD
    ):
        raise ProductionPaperEpochLineageError(
            "Fresh epoch starting balance must "
            "remain exactly $1,000 simulated"
        )

    _validate_code_revision(
        metadata["code_revision"]
    )

    validation_run_id = (
        validate_validation_run_id(
            metadata["validation_run_id"]
        )
    )

    if (
        metadata["historical_evidence_policy"]
        != HISTORICAL_EVIDENCE_POLICY
    ):
        raise ProductionPaperEpochLineageError(
            "Historical evidence must remain "
            "archive-preserved"
        )

    if (
        metadata[
            "automatic_champion_promotion_allowed"
        ]
        is not False
    ):
        raise ProductionPaperEpochLineageError(
            "Automatic Champion promotion "
            "must remain disabled"
        )

    evidence_scope = metadata[
        "evidence_scope"
    ]

    if not isinstance(
        evidence_scope,
        dict,
    ):
        raise ProductionPaperEpochLineageError(
            "evidence_scope must be a dictionary"
        )

    if (
        set(evidence_scope)
        != _REQUIRED_EVIDENCE_SCOPE_KEYS
    ):
        raise ProductionPaperEpochLineageError(
            "evidence_scope contains missing or "
            "unexpected fields"
        )

    expected_scope = {
        "paper_account_epoch_id": epoch_id,
        "daily_limits_epoch_id": epoch_id,
        "execution_quality_epoch_id": epoch_id,
        "champion_challenger_epoch_id": (
            epoch_id
        ),
        "held_out_validation_run_id": (
            validation_run_id
        ),
    }

    if evidence_scope != expected_scope:
        raise ProductionPaperEpochLineageError(
            "Evidence scope does not match "
            "the active epoch"
        )

    predecessor = metadata["predecessor"]

    if predecessor is not None:
        if not isinstance(
            predecessor,
            dict,
        ):
            raise ProductionPaperEpochLineageError(
                "predecessor must be null or "
                "a dictionary"
            )

        if (
            set(predecessor)
            != _REQUIRED_PREDECESSOR_KEYS
        ):
            raise ProductionPaperEpochLineageError(
                "predecessor contains missing or "
                "unexpected fields"
            )

        predecessor_epoch_id = (
            validate_epoch_id(
                predecessor["epoch_id"]
            )
        )

        if predecessor_epoch_id == epoch_id:
            raise ProductionPaperEpochLineageError(
                "An epoch cannot be its own predecessor"
            )

        _validate_archive_relative_path(
            predecessor[
                "archive_relative_path"
            ]
        )

        _validate_sha256(
            predecessor["manifest_sha256"],
            field_name=(
                "predecessor.manifest_sha256"
            ),
        )

    return metadata


def serialize_epoch_lineage(
    metadata: dict[str, Any],
) -> bytes:
    """Return deterministic validated JSON bytes."""

    validate_epoch_lineage(metadata)

    return (
        json.dumps(
            metadata,
            indent=2,
            sort_keys=True,
        )
        + "\n"
    ).encode("utf-8")


def epoch_lineage_sha256(
    metadata: dict[str, Any],
) -> str:
    """Fingerprint deterministic lineage metadata."""

    return hashlib.sha256(
        serialize_epoch_lineage(metadata)
    ).hexdigest()


def save_epoch_lineage(
    path: Path,
    metadata: dict[str, Any],
    *,
    overwrite: bool = False,
) -> None:
    """Atomically save validated lineage metadata.

    Runtime rollover code must opt in explicitly before
    replacing an existing active lineage file.
    """

    path = Path(path)

    payload = serialize_epoch_lineage(
        metadata
    )

    if path.exists() and not overwrite:
        raise FileExistsError(
            f"Epoch lineage already exists: {path}"
        )

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temp_path: Path | None = None

    try:
        with tempfile.NamedTemporaryFile(
            "wb",
            dir=path.parent,
            prefix=f"{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
            temp_path = Path(handle.name)

        os.replace(
            temp_path,
            path,
        )

    finally:
        if (
            temp_path is not None
            and temp_path.exists()
        ):
            temp_path.unlink()


def load_epoch_lineage(
    path: Path,
) -> dict[str, Any]:
    """Load and validate persisted lineage metadata."""

    path = Path(path)

    if not path.is_file():
        raise FileNotFoundError(
            f"Epoch lineage missing: {path}"
        )

    try:
        metadata = json.loads(
            path.read_text(
                encoding="utf-8"
            )
        )
    except json.JSONDecodeError as exc:
        raise ProductionPaperEpochLineageError(
            "Epoch lineage contains invalid JSON"
        ) from exc

    validate_epoch_lineage(metadata)

    return metadata
