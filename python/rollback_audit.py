"""Immutable audit history for manually executed Champion rollbacks."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import tempfile
from typing import Any

from python.champion_config_store import validate_champion_config
from python.storage_paths import data_path


ROLLBACK_AUDIT_VERSION = "rollback_audit_v1"
ROLLBACK_AUDIT_PATH = data_path("rollback_audit_history.json")
ROLLBACK_AUDIT_GENESIS_HASH = "0" * 64


class RollbackAuditError(RuntimeError):
    """Raised when rollback audit history cannot be trusted."""


def _canonical_hash(record: dict[str, Any]) -> str:
    payload = dict(record)
    payload.pop("record_hash", None)
    try:
        encoded = json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise RollbackAuditError(
            "Rollback audit record is not canonical JSON."
        ) from exc
    return hashlib.sha256(encoded).hexdigest()


def _require_string(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise RollbackAuditError(f"{name} must be a non-empty string.")
    return value


def _timestamp(value: str | None = None) -> str:
    if value is None:
        return datetime.now(timezone.utc).isoformat()
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise RollbackAuditError("recorded_at is invalid.") from exc
    if parsed.tzinfo is None:
        raise RollbackAuditError("recorded_at must include a timezone.")
    return value


def build_rollback_audit_record(
    *,
    previous_champion: dict[str, Any],
    restored_champion: dict[str, Any],
    rollback_request: dict[str, Any],
    previous_record_hash: str,
    recorded_at: str | None = None,
) -> dict[str, Any]:
    previous = validate_champion_config(deepcopy(previous_champion))
    restored = validate_champion_config(deepcopy(restored_champion))
    request = deepcopy(rollback_request)

    if not isinstance(request, dict):
        raise RollbackAuditError("rollback_request must be a mapping.")
    if len(previous_record_hash) != 64:
        raise RollbackAuditError("previous_record_hash is invalid.")

    request_id = _require_string(
        request.get("rollback_request_id"),
        "rollback_request_id",
    )
    promotion_request_id = _require_string(
        request.get("promotion_request_id"),
        "promotion_request_id",
    )
    snapshot_record_hash = _require_string(
        request.get("snapshot_record_hash"),
        "snapshot_record_hash",
    )
    manual_gate_version = _require_string(
        request.get("manual_gate_version"),
        "manual_gate_version",
    )

    if request.get("from_champion_version") != previous["champion_version"]:
        raise RollbackAuditError("Rollback request source Champion mismatch.")
    if request.get("to_champion_version") != restored["champion_version"]:
        raise RollbackAuditError("Rollback request target Champion mismatch.")
    if (
        request.get("from_parameters_fingerprint")
        != previous["parameters_fingerprint"]
    ):
        raise RollbackAuditError("Rollback request source fingerprint mismatch.")
    if (
        request.get("to_parameters_fingerprint")
        != restored["parameters_fingerprint"]
    ):
        raise RollbackAuditError("Rollback request target fingerprint mismatch.")

    required_true = (
        "manual_approval_received",
        "requires_manual_execution",
    )
    for field in required_true:
        if request.get(field) is not True:
            raise RollbackAuditError(f"{field} must be true.")

    required_false = (
        "automatic_execution",
        "automatic_rollback_allowed",
        "automatic_champion_promotion_allowed",
        "unattended_promotion_allowed",
        "real_money_execution_allowed",
    )
    for field in required_false:
        if request.get(field) is not False:
            raise RollbackAuditError(f"{field} must be false.")

    record = {
        "audit_version": ROLLBACK_AUDIT_VERSION,
        "event_id": f"rollback_audit_{request_id}",
        "recorded_at": _timestamp(recorded_at),
        "rollback_request_id": request_id,
        "promotion_request_id": promotion_request_id,
        "snapshot_record_hash": snapshot_record_hash,
        "from_champion_version": previous["champion_version"],
        "to_champion_version": restored["champion_version"],
        "from_parameters_fingerprint": previous["parameters_fingerprint"],
        "to_parameters_fingerprint": restored["parameters_fingerprint"],
        "manual_gate_version": manual_gate_version,
        "manual_approval_received": True,
        "requires_manual_execution": True,
        "automatic_execution": False,
        "rollback_executed": True,
        "champion_mutation_performed": True,
        "automatic_rollback_allowed": False,
        "automatic_champion_promotion_allowed": False,
        "unattended_promotion_allowed": False,
        "real_money_execution_allowed": False,
        "previous_record_hash": previous_record_hash,
    }
    record["record_hash"] = _canonical_hash(record)
    validate_rollback_audit_record(
        record,
        expected_previous_hash=previous_record_hash,
    )
    return record


def validate_rollback_audit_record(
    record: dict[str, Any],
    *,
    expected_previous_hash: str | None = None,
) -> None:
    if not isinstance(record, dict):
        raise RollbackAuditError("Rollback audit record must be a mapping.")

    expected_fields = {
        "audit_version",
        "event_id",
        "recorded_at",
        "rollback_request_id",
        "promotion_request_id",
        "snapshot_record_hash",
        "from_champion_version",
        "to_champion_version",
        "from_parameters_fingerprint",
        "to_parameters_fingerprint",
        "manual_gate_version",
        "manual_approval_received",
        "requires_manual_execution",
        "automatic_execution",
        "rollback_executed",
        "champion_mutation_performed",
        "automatic_rollback_allowed",
        "automatic_champion_promotion_allowed",
        "unattended_promotion_allowed",
        "real_money_execution_allowed",
        "previous_record_hash",
        "record_hash",
    }
    if set(record) != expected_fields:
        raise RollbackAuditError("Rollback audit record schema mismatch.")
    if record["audit_version"] != ROLLBACK_AUDIT_VERSION:
        raise RollbackAuditError("Rollback audit version mismatch.")

    for field in (
        "event_id",
        "recorded_at",
        "rollback_request_id",
        "promotion_request_id",
        "snapshot_record_hash",
        "from_champion_version",
        "to_champion_version",
        "from_parameters_fingerprint",
        "to_parameters_fingerprint",
        "manual_gate_version",
        "previous_record_hash",
        "record_hash",
    ):
        _require_string(record.get(field), field)

    if record["event_id"] != f'rollback_audit_{record["rollback_request_id"]}':
        raise RollbackAuditError("Rollback audit event ID mismatch.")

    for field in (
        "manual_approval_received",
        "requires_manual_execution",
        "rollback_executed",
        "champion_mutation_performed",
    ):
        if record[field] is not True:
            raise RollbackAuditError(f"{field} must be true.")

    for field in (
        "automatic_execution",
        "automatic_rollback_allowed",
        "automatic_champion_promotion_allowed",
        "unattended_promotion_allowed",
        "real_money_execution_allowed",
    ):
        if record[field] is not False:
            raise RollbackAuditError(f"{field} must be false.")

    _timestamp(record["recorded_at"])

    if len(record["previous_record_hash"]) != 64:
        raise RollbackAuditError("Rollback audit previous hash is invalid.")
    if len(record["record_hash"]) != 64:
        raise RollbackAuditError("Rollback audit record hash is invalid.")
    if (
        expected_previous_hash is not None
        and record["previous_record_hash"] != expected_previous_hash
    ):
        raise RollbackAuditError("Rollback audit hash chain is broken.")
    if record["record_hash"] != _canonical_hash(record):
        raise RollbackAuditError("Rollback audit integrity check failed.")


def validate_rollback_audit_history(
    history: Any,
) -> list[dict[str, Any]]:
    if not isinstance(history, list):
        raise RollbackAuditError("Rollback audit history must be a list.")

    previous_hash = ROLLBACK_AUDIT_GENESIS_HASH
    event_ids: set[str] = set()
    request_ids: set[str] = set()

    for record in history:
        validate_rollback_audit_record(
            record,
            expected_previous_hash=previous_hash,
        )
        if record["event_id"] in event_ids:
            raise RollbackAuditError("Duplicate rollback audit event.")
        if record["rollback_request_id"] in request_ids:
            raise RollbackAuditError("Duplicate rollback request audit.")
        event_ids.add(record["event_id"])
        request_ids.add(record["rollback_request_id"])
        previous_hash = record["record_hash"]

    return deepcopy(history)


def load_rollback_audit_history(
    path: Path = ROLLBACK_AUDIT_PATH,
) -> list[dict[str, Any]]:
    history_path = Path(path)
    if not history_path.exists():
        return []
    try:
        history = json.loads(history_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RollbackAuditError(
            "Rollback audit history could not be loaded."
        ) from exc
    return validate_rollback_audit_history(history)


def _atomic_write_history(
    history: list[dict[str, Any]],
    path: Path,
) -> None:
    validated = validate_rollback_audit_history(history)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temp_file:
            temp_path = Path(temp_file.name)
            json.dump(
                validated,
                temp_file,
                indent=2,
                sort_keys=True,
                allow_nan=False,
            )
            temp_file.write("\n")
            temp_file.flush()
            os.fsync(temp_file.fileno())

        staged = json.loads(temp_path.read_text(encoding="utf-8"))
        validate_rollback_audit_history(staged)
        if staged != validated:
            raise RollbackAuditError(
                "Staged rollback audit does not match intended history."
            )
        os.replace(temp_path, path)
        temp_path = None

        if load_rollback_audit_history(path) != validated:
            raise RollbackAuditError(
                "Persisted rollback audit verification failed."
            )
    except RollbackAuditError:
        raise
    except (OSError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise RollbackAuditError(
            "Rollback audit history could not be persisted."
        ) from exc
    finally:
        if temp_path is not None and temp_path.exists():
            try:
                temp_path.unlink()
            except OSError:
                pass


def find_rollback_audit_record(
    rollback_request_id: str,
    *,
    path: Path = ROLLBACK_AUDIT_PATH,
) -> dict[str, Any] | None:
    request_id = _require_string(
        rollback_request_id,
        "rollback_request_id",
    )
    matches = [
        record
        for record in load_rollback_audit_history(path)
        if record["rollback_request_id"] == request_id
    ]
    if len(matches) > 1:
        raise RollbackAuditError("Multiple rollback audit records found.")
    return deepcopy(matches[0]) if matches else None


def append_rollback_audit_record(
    *,
    previous_champion: dict[str, Any],
    restored_champion: dict[str, Any],
    rollback_request: dict[str, Any],
    path: Path = ROLLBACK_AUDIT_PATH,
    recorded_at: str | None = None,
) -> dict[str, Any]:
    history_path = Path(path)
    history = load_rollback_audit_history(history_path)
    request_id = _require_string(
        rollback_request.get("rollback_request_id"),
        "rollback_request_id",
    )

    existing = [
        record
        for record in history
        if record["rollback_request_id"] == request_id
    ]
    if existing:
        if len(existing) != 1:
            raise RollbackAuditError("Multiple rollback audit records found.")
        record = existing[0]
        if (
            record["promotion_request_id"]
            != rollback_request.get("promotion_request_id")
            or record["snapshot_record_hash"]
            != rollback_request.get("snapshot_record_hash")
            or record["from_champion_version"]
            != previous_champion.get("champion_version")
            or record["to_champion_version"]
            != restored_champion.get("champion_version")
        ):
            raise RollbackAuditError(
                "Existing rollback audit conflicts with request."
            )
        return deepcopy(record)

    previous_hash = (
        history[-1]["record_hash"]
        if history
        else ROLLBACK_AUDIT_GENESIS_HASH
    )
    record = build_rollback_audit_record(
        previous_champion=previous_champion,
        restored_champion=restored_champion,
        rollback_request=rollback_request,
        previous_record_hash=previous_hash,
        recorded_at=recorded_at,
    )
    updated = [*history, record]
    _atomic_write_history(updated, history_path)
    return deepcopy(record)
