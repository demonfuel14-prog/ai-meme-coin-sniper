"""Immutable pre-promotion Champion rollback snapshots.

Step 14 records the exact source Champion before the canonical
Champion can be replaced. This module does not execute rollback.

Automatic rollback, automatic promotion, unattended promotion,
and real-money execution remain disabled.
"""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import tempfile
from typing import Any, Mapping

from python.champion_config_store import (
    ChampionConfigStoreError,
    validate_champion_config,
)
from python.champion_versioning import (
    resolve_promotion_target_version,
)
from python.storage_paths import data_path


ROLLBACK_SNAPSHOT_VERSION = "rollback_snapshot_v1"

ROLLBACK_SNAPSHOT_HISTORY_PATH = data_path(
    "rollback_snapshot_history.json"
)

ROLLBACK_SNAPSHOT_GENESIS_HASH = "0" * 64


class RollbackSnapshotError(RuntimeError):
    """Raised when rollback snapshot history cannot be trusted."""


def _now() -> str:
    return datetime.now(
        timezone.utc
    ).isoformat()


def _canonical_json(value: Any) -> str:
    try:
        return json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
    except (
        TypeError,
        ValueError,
    ) as exc:
        raise RollbackSnapshotError(
            "Rollback snapshot data is not "
            "canonical JSON."
        ) from exc


def _sha256(value: Any) -> str:
    return hashlib.sha256(
        _canonical_json(value).encode(
            "utf-8"
        )
    ).hexdigest()


def _validated_champion(
    value: Any,
    label: str,
) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise RollbackSnapshotError(
            f"{label} must be a Champion "
            "configuration."
        )

    candidate = deepcopy(value)

    try:
        validate_champion_config(
            candidate
        )
    except ChampionConfigStoreError as exc:
        raise RollbackSnapshotError(
            f"{label} is invalid."
        ) from exc

    return candidate


def _require_nonempty_string(
    value: Any,
    label: str,
) -> str:
    if (
        not isinstance(value, str)
        or not value
        or value != value.strip()
    ):
        raise RollbackSnapshotError(
            f"{label} must be a non-empty "
            "trimmed string."
        )

    return value


def _validate_request_against_champions(
    *,
    promotion_request: Mapping[str, Any],
    source_champion: dict[str, Any],
    target_champion: dict[str, Any],
) -> None:
    if not isinstance(
        promotion_request,
        Mapping,
    ):
        raise RollbackSnapshotError(
            "Promotion request must be a mapping."
        )

    for field in (
        "request_id",
        "request_version",
        "test_id",
        "proposal_id",
        "from_champion_version",
        "candidate_version",
    ):
        _require_nonempty_string(
            promotion_request.get(field),
            f"promotion_request.{field}",
        )

    if (
        promotion_request[
            "from_champion_version"
        ]
        != source_champion[
            "champion_version"
        ]
    ):
        raise RollbackSnapshotError(
            "Promotion request source Champion "
            "does not match rollback source."
        )

    resolved_target = (
        resolve_promotion_target_version(
            promotion_request
        )
    )

    if (
        resolved_target is None
        or resolved_target
        != target_champion[
            "champion_version"
        ]
    ):
        raise RollbackSnapshotError(
            "Promotion request target Champion "
            "does not match rollback target."
        )

    from_parameters = (
        promotion_request.get(
            "from_parameters"
        )
    )

    if (
        from_parameters is not None
        and from_parameters
        != source_champion["parameters"]
    ):
        raise RollbackSnapshotError(
            "Promotion request source parameter "
            "snapshot does not match rollback "
            "source Champion."
        )

    candidate_parameters = (
        promotion_request.get(
            "candidate_parameters"
        )
    )

    if (
        candidate_parameters is not None
        and candidate_parameters
        != target_champion["parameters"]
    ):
        raise RollbackSnapshotError(
            "Promotion request candidate parameter "
            "snapshot does not match rollback "
            "target Champion."
        )


def _record_hash_payload(
    record: Mapping[str, Any],
) -> dict[str, Any]:
    payload = deepcopy(
        dict(record)
    )
    payload.pop(
        "record_hash",
        None,
    )
    return payload


def _compute_record_hash(
    record: Mapping[str, Any],
) -> str:
    return _sha256(
        _record_hash_payload(record)
    )


def build_rollback_snapshot_record(
    *,
    previous_champion: dict[str, Any],
    new_champion: dict[str, Any],
    promotion_request: Mapping[str, Any],
    previous_record_hash: str,
    created_at: str | None = None,
) -> dict[str, Any]:
    source = _validated_champion(
        previous_champion,
        "previous_champion",
    )
    target = _validated_champion(
        new_champion,
        "new_champion",
    )

    if source == target:
        raise RollbackSnapshotError(
            "Rollback source and target "
            "Champions must differ."
        )

    _validate_request_against_champions(
        promotion_request=promotion_request,
        source_champion=source,
        target_champion=target,
    )

    previous_hash = (
        _require_nonempty_string(
            previous_record_hash,
            "previous_record_hash",
        )
    )

    if len(previous_hash) != 64:
        raise RollbackSnapshotError(
            "Previous rollback snapshot hash "
            "must contain 64 hexadecimal "
            "characters."
        )

    try:
        int(
            previous_hash,
            16,
        )
    except ValueError as exc:
        raise RollbackSnapshotError(
            "Previous rollback snapshot hash "
            "must be hexadecimal."
        ) from exc

    request_id = promotion_request[
        "request_id"
    ]

    timestamp = (
        created_at
        if created_at is not None
        else _now()
    )

    _require_nonempty_string(
        timestamp,
        "created_at",
    )

    record = {
        "snapshot_version": (
            ROLLBACK_SNAPSHOT_VERSION
        ),
        "snapshot_id": (
            f"rollback_snapshot_{request_id}"
        ),
        "request_id": request_id,
        "request_version": (
            promotion_request[
                "request_version"
            ]
        ),
        "test_id": (
            promotion_request[
                "test_id"
            ]
        ),
        "proposal_id": (
            promotion_request[
                "proposal_id"
            ]
        ),
        "source_champion": source,
        "target_champion": target,
        "promotion_request_fingerprint": (
            _sha256(
                dict(promotion_request)
            )
        ),
        "created_at": timestamp,
        "previous_record_hash": (
            previous_hash
        ),
        "automatic_rollback_allowed": False,
        "rollback_executed": False,
        "record_hash": "",
    }

    record["record_hash"] = (
        _compute_record_hash(record)
    )

    return record


def validate_rollback_snapshot_record(
    record: Any,
    *,
    expected_previous_hash: str,
) -> dict[str, Any]:
    if not isinstance(record, dict):
        raise RollbackSnapshotError(
            "Rollback snapshot record "
            "must be a mapping."
        )

    required = {
        "snapshot_version",
        "snapshot_id",
        "request_id",
        "request_version",
        "test_id",
        "proposal_id",
        "source_champion",
        "target_champion",
        "promotion_request_fingerprint",
        "created_at",
        "previous_record_hash",
        "automatic_rollback_allowed",
        "rollback_executed",
        "record_hash",
    }

    if set(record) != required:
        raise RollbackSnapshotError(
            "Rollback snapshot schema "
            "is invalid."
        )

    if (
        record["snapshot_version"]
        != ROLLBACK_SNAPSHOT_VERSION
    ):
        raise RollbackSnapshotError(
            "Unsupported rollback snapshot "
            "version."
        )

    request_id = _require_nonempty_string(
        record["request_id"],
        "request_id",
    )

    expected_snapshot_id = (
        f"rollback_snapshot_{request_id}"
    )

    if (
        record["snapshot_id"]
        != expected_snapshot_id
    ):
        raise RollbackSnapshotError(
            "Rollback snapshot ID does not "
            "match request ID."
        )

    for field in (
        "request_version",
        "test_id",
        "proposal_id",
        "created_at",
    ):
        _require_nonempty_string(
            record[field],
            field,
        )

    source = _validated_champion(
        record["source_champion"],
        "source_champion",
    )
    target = _validated_champion(
        record["target_champion"],
        "target_champion",
    )

    if source == target:
        raise RollbackSnapshotError(
            "Rollback snapshot source and "
            "target cannot be identical."
        )

    if (
        record["previous_record_hash"]
        != expected_previous_hash
    ):
        raise RollbackSnapshotError(
            "Rollback snapshot hash chain "
            "is broken."
        )

    for field in (
        "promotion_request_fingerprint",
        "record_hash",
    ):
        value = _require_nonempty_string(
            record[field],
            field,
        )

        if len(value) != 64:
            raise RollbackSnapshotError(
                f"{field} must contain 64 "
                "hexadecimal characters."
            )

        try:
            int(
                value,
                16,
            )
        except ValueError as exc:
            raise RollbackSnapshotError(
                f"{field} must be hexadecimal."
            ) from exc

    if (
        record["automatic_rollback_allowed"]
        is not False
    ):
        raise RollbackSnapshotError(
            "Automatic rollback must remain "
            "disabled."
        )

    if record["rollback_executed"] is not False:
        raise RollbackSnapshotError(
            "Step 14 snapshot cannot execute "
            "rollback."
        )

    expected_hash = (
        _compute_record_hash(record)
    )

    if record["record_hash"] != expected_hash:
        raise RollbackSnapshotError(
            "Rollback snapshot record hash "
            "is invalid."
        )

    return deepcopy(record)


def validate_rollback_snapshot_history(
    history: Any,
) -> list[dict[str, Any]]:
    if not isinstance(history, list):
        raise RollbackSnapshotError(
            "Rollback snapshot history "
            "must be a list."
        )

    validated = []
    previous_hash = (
        ROLLBACK_SNAPSHOT_GENESIS_HASH
    )
    request_ids = set()
    snapshot_ids = set()

    for record in history:
        validated_record = (
            validate_rollback_snapshot_record(
                record,
                expected_previous_hash=(
                    previous_hash
                ),
            )
        )

        request_id = (
            validated_record["request_id"]
        )
        snapshot_id = (
            validated_record["snapshot_id"]
        )

        if request_id in request_ids:
            raise RollbackSnapshotError(
                "Duplicate rollback snapshot "
                "request ID."
            )

        if snapshot_id in snapshot_ids:
            raise RollbackSnapshotError(
                "Duplicate rollback snapshot ID."
            )

        request_ids.add(request_id)
        snapshot_ids.add(snapshot_id)

        previous_hash = (
            validated_record["record_hash"]
        )

        validated.append(
            validated_record
        )

    return validated


def load_rollback_snapshot_history(
    path: Path = (
        ROLLBACK_SNAPSHOT_HISTORY_PATH
    ),
) -> list[dict[str, Any]]:
    history_path = Path(path)

    if not history_path.exists():
        return []

    try:
        raw = json.loads(
            history_path.read_text(
                encoding="utf-8"
            )
        )
    except (
        OSError,
        json.JSONDecodeError,
    ) as exc:
        raise RollbackSnapshotError(
            "Rollback snapshot history "
            "could not be loaded."
        ) from exc

    return validate_rollback_snapshot_history(
        raw
    )


def _atomic_write_history(
    history: list[dict[str, Any]],
    path: Path,
) -> None:
    history_path = Path(path)

    validated = (
        validate_rollback_snapshot_history(
            history
        )
    )

    history_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=history_path.parent,
            prefix=f".{history_path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temp_file:
            temp_path = Path(
                temp_file.name
            )

            json.dump(
                validated,
                temp_file,
                indent=2,
                sort_keys=True,
                allow_nan=False,
            )

            temp_file.write("\n")
            temp_file.flush()
            os.fsync(
                temp_file.fileno()
            )

        try:
            staged = json.loads(
                temp_path.read_text(
                    encoding="utf-8"
                )
            )
        except (
            OSError,
            json.JSONDecodeError,
        ) as exc:
            raise RollbackSnapshotError(
                "Staged rollback snapshot "
                "history could not be verified."
            ) from exc

        staged_validated = (
            validate_rollback_snapshot_history(
                staged
            )
        )

        if staged_validated != validated:
            raise RollbackSnapshotError(
                "Staged rollback snapshot "
                "history changed before commit."
            )

        os.replace(
            temp_path,
            history_path,
        )

        temp_path = None

        persisted = (
            load_rollback_snapshot_history(
                history_path
            )
        )

        if persisted != validated:
            raise RollbackSnapshotError(
                "Persisted rollback snapshot "
                "history does not match staged "
                "history."
            )

    except RollbackSnapshotError:
        raise

    except (
        OSError,
        TypeError,
        ValueError,
    ) as exc:
        raise RollbackSnapshotError(
            "Rollback snapshot history "
            "could not be persisted atomically."
        ) from exc

    finally:
        if (
            temp_path is not None
            and temp_path.exists()
        ):
            try:
                temp_path.unlink()
            except OSError:
                pass


def append_pre_promotion_rollback_snapshot(
    *,
    previous_champion: dict[str, Any],
    new_champion: dict[str, Any],
    promotion_request: Mapping[str, Any],
    path: Path = (
        ROLLBACK_SNAPSHOT_HISTORY_PATH
    ),
) -> dict[str, Any]:
    """Persist source Champion before canonical promotion mutation.

    Repeating the exact same request is an idempotent no-op.
    Conflicting reuse of a request ID fails closed.
    """

    history_path = Path(path)

    history = (
        load_rollback_snapshot_history(
            history_path
        )
    )

    request_id = _require_nonempty_string(
        promotion_request.get(
            "request_id"
        ),
        "promotion_request.request_id",
    )

    request_fingerprint = _sha256(
        dict(promotion_request)
    )

    source = _validated_champion(
        previous_champion,
        "previous_champion",
    )
    target = _validated_champion(
        new_champion,
        "new_champion",
    )

    _validate_request_against_champions(
        promotion_request=promotion_request,
        source_champion=source,
        target_champion=target,
    )

    matches = [
        record
        for record in history
        if record["request_id"]
        == request_id
    ]

    if len(matches) > 1:
        raise RollbackSnapshotError(
            "Multiple rollback snapshots "
            "exist for one request."
        )

    if len(matches) == 1:
        existing = matches[0]

        same_snapshot = (
            existing["source_champion"]
            == source
            and existing["target_champion"]
            == target
            and existing[
                "promotion_request_fingerprint"
            ]
            == request_fingerprint
            and existing["test_id"]
            == promotion_request["test_id"]
            and existing["proposal_id"]
            == promotion_request["proposal_id"]
            and existing["request_version"]
            == promotion_request[
                "request_version"
            ]
        )

        if not same_snapshot:
            raise RollbackSnapshotError(
                "Existing rollback snapshot "
                "conflicts with promotion request."
            )

        return deepcopy(existing)

    previous_hash = (
        history[-1]["record_hash"]
        if history
        else ROLLBACK_SNAPSHOT_GENESIS_HASH
    )

    record = build_rollback_snapshot_record(
        previous_champion=source,
        new_champion=target,
        promotion_request=promotion_request,
        previous_record_hash=previous_hash,
    )

    updated = [
        *history,
        record,
    ]

    _atomic_write_history(
        updated,
        history_path,
    )

    persisted = (
        load_rollback_snapshot_history(
            history_path
        )
    )

    matches = [
        item
        for item in persisted
        if item["request_id"]
        == request_id
    ]

    if len(matches) != 1:
        raise RollbackSnapshotError(
            "Persisted rollback snapshot "
            "could not be uniquely verified."
        )

    return deepcopy(matches[0])
