"""Protected, explicitly manual Champion rollback executor."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import tempfile
from typing import Any

from python.champion_config_store import (
    CHAMPION_CONFIG_PATH,
    ChampionConfigStoreError,
    load_champion_config,
    replace_champion_config_atomically,
    validate_champion_config,
)
from python.champion_promotion_contract import (
    AUTOMATIC_CHAMPION_PROMOTION_ALLOWED,
    AUTOMATIC_ROLLBACK_ALLOWED,
    REAL_MONEY_EXECUTION_ALLOWED,
    ROLLBACK_REQUIRES_MANUAL_APPROVAL,
    UNATTENDED_PROMOTION_ALLOWED,
)
from python.rollback_audit import (
    ROLLBACK_AUDIT_PATH,
    RollbackAuditError,
    append_rollback_audit_record,
    find_rollback_audit_record,
)
from python.rollback_snapshot import (
    ROLLBACK_SNAPSHOT_HISTORY_PATH,
    RollbackSnapshotError,
    load_rollback_snapshot_history,
)
from python.storage_paths import data_path


MANUAL_ROLLBACK_GATE_VERSION = "manual_rollback_gate_v1"
ROLLBACK_REQUEST_VERSION = "rollback_request_v1"
ROLLBACK_REQUEST_STATUS_AUTHORIZED = "AUTHORIZED_PENDING_ROLLBACK"
ROLLBACK_EXECUTOR_VERSION = "manual_rollback_executor_v1"

ROLLBACK_RECOVERY_VERSION = "rollback_recovery_v1"
ROLLBACK_RECOVERY_PATH = data_path("rollback_recovery_state.json")
ROLLBACK_RECOVERY_PREPARED = "PREPARED"
ROLLBACK_RECOVERY_COMMITTING = "COMMITTING"
ROLLBACK_RECOVERY_COMPLETED = "COMPLETED"
ROLLBACK_RECOVERY_STATUSES = frozenset(
    {
        ROLLBACK_RECOVERY_PREPARED,
        ROLLBACK_RECOVERY_COMMITTING,
        ROLLBACK_RECOVERY_COMPLETED,
    }
)


class ManualRollbackError(RuntimeError):
    """Raised when a protected manual rollback cannot safely continue."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _require_string(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ManualRollbackError(f"{name} must be a non-empty string.")
    return value


def _require_global_safety() -> None:
    if AUTOMATIC_CHAMPION_PROMOTION_ALLOWED is not False:
        raise ManualRollbackError("Automatic Champion promotion must be disabled.")
    if UNATTENDED_PROMOTION_ALLOWED is not False:
        raise ManualRollbackError("Unattended promotion must be disabled.")
    if REAL_MONEY_EXECUTION_ALLOWED is not False:
        raise ManualRollbackError("Real-money execution must be disabled.")
    if AUTOMATIC_ROLLBACK_ALLOWED is not False:
        raise ManualRollbackError("Automatic rollback must be disabled.")
    if ROLLBACK_REQUIRES_MANUAL_APPROVAL is not True:
        raise ManualRollbackError("Rollback must require manual approval.")


def _validated_champion(value: Any, name: str) -> dict[str, Any]:
    try:
        return validate_champion_config(deepcopy(value))
    except Exception as exc:
        raise ManualRollbackError(f"{name} is not a valid Champion.") from exc


def _champions_equal(
    left: dict[str, Any],
    right: dict[str, Any],
) -> bool:
    return left == right


def _load_bound_snapshot(
    *,
    promotion_request_id: str,
    snapshot_record_hash: str,
    snapshot_path: Path,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    try:
        history = load_rollback_snapshot_history(snapshot_path)
    except RollbackSnapshotError as exc:
        raise ManualRollbackError(
            "Rollback snapshot history cannot be trusted."
        ) from exc

    matches = [
        item
        for item in history
        if item.get("request_id") == promotion_request_id
        and item.get("record_hash") == snapshot_record_hash
    ]
    if len(matches) != 1:
        raise ManualRollbackError(
            "Exactly one matching rollback snapshot is required."
        )

    snapshot = deepcopy(matches[0])
    source = _validated_champion(
        snapshot.get("source_champion"),
        "snapshot source Champion",
    )
    target = _validated_champion(
        snapshot.get("target_champion"),
        "snapshot target Champion",
    )

    if _champions_equal(source, target):
        raise ManualRollbackError(
            "Rollback source and target Champions must differ."
        )
    if snapshot.get("automatic_rollback_allowed") is not False:
        raise ManualRollbackError(
            "Snapshot unexpectedly permits automatic rollback."
        )
    if snapshot.get("rollback_executed") is not False:
        raise ManualRollbackError(
            "Pre-promotion snapshot must not claim rollback execution."
        )

    return snapshot, source, target


def create_manual_rollback_request(
    *,
    promotion_request_id: str,
    snapshot_record_hash: str,
    manual_approval: bool,
    champion_path: Path = CHAMPION_CONFIG_PATH,
    snapshot_path: Path = ROLLBACK_SNAPSHOT_HISTORY_PATH,
) -> dict[str, Any]:
    """Authorize a rollback request without mutating Champion."""
    _require_global_safety()

    promotion_id = _require_string(
        promotion_request_id,
        "promotion_request_id",
    )
    snapshot_hash = _require_string(
        snapshot_record_hash,
        "snapshot_record_hash",
    )
    if manual_approval is not True:
        raise ManualRollbackError(
            "Explicit manual rollback approval is required."
        )

    current = load_champion_config(champion_path)
    if current is None:
        raise ManualRollbackError("Canonical Champion is missing.")
    current = _validated_champion(current, "canonical Champion")

    _, source, target = _load_bound_snapshot(
        promotion_request_id=promotion_id,
        snapshot_record_hash=snapshot_hash,
        snapshot_path=Path(snapshot_path),
    )

    if not _champions_equal(current, target):
        raise ManualRollbackError(
            "Canonical Champion no longer matches the snapshotted "
            "post-promotion Champion."
        )

    return {
        "request_version": ROLLBACK_REQUEST_VERSION,
        "rollback_request_id": f"rollback_request_{promotion_id}",
        "status": ROLLBACK_REQUEST_STATUS_AUTHORIZED,
        "promotion_request_id": promotion_id,
        "snapshot_record_hash": snapshot_hash,
        "from_champion_version": target["champion_version"],
        "to_champion_version": source["champion_version"],
        "from_parameters_fingerprint": target["parameters_fingerprint"],
        "to_parameters_fingerprint": source["parameters_fingerprint"],
        "manual_gate_version": MANUAL_ROLLBACK_GATE_VERSION,
        "manual_approval_received": True,
        "requires_manual_execution": True,
        "automatic_execution": False,
        "champion_mutation_performed": False,
        "rollback_executed": False,
        "automatic_rollback_allowed": False,
        "automatic_champion_promotion_allowed": False,
        "unattended_promotion_allowed": False,
        "real_money_execution_allowed": False,
    }


def evaluate_manual_rollback_gate(
    *,
    promotion_request_id: str,
    snapshot_record_hash: str,
    manual_approval: bool,
    champion_path: Path = CHAMPION_CONFIG_PATH,
    snapshot_path: Path = ROLLBACK_SNAPSHOT_HISTORY_PATH,
) -> dict[str, Any]:
    """Evaluate the explicit human rollback gate without mutation."""
    try:
        request = create_manual_rollback_request(
            promotion_request_id=promotion_request_id,
            snapshot_record_hash=snapshot_record_hash,
            manual_approval=manual_approval,
            champion_path=champion_path,
            snapshot_path=snapshot_path,
        )
    except ManualRollbackError as exc:
        return {
            "gate_version": MANUAL_ROLLBACK_GATE_VERSION,
            "authorized_for_manual_rollback": False,
            "reason": str(exc),
            "rollback_request": None,
            "champion_mutation_performed": False,
            "rollback_executed": False,
            "automatic_rollback_allowed": False,
            "real_money_execution_allowed": False,
        }

    return {
        "gate_version": MANUAL_ROLLBACK_GATE_VERSION,
        "authorized_for_manual_rollback": True,
        "reason": None,
        "rollback_request": deepcopy(request),
        "champion_mutation_performed": False,
        "rollback_executed": False,
        "automatic_rollback_allowed": False,
        "real_money_execution_allowed": False,
    }


def _validate_request(
    request: Any,
    *,
    snapshot_path: Path,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
    if not isinstance(request, dict):
        raise ManualRollbackError("rollback_request must be a mapping.")

    expected_fields = {
        "request_version",
        "rollback_request_id",
        "status",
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
        "champion_mutation_performed",
        "rollback_executed",
        "automatic_rollback_allowed",
        "automatic_champion_promotion_allowed",
        "unattended_promotion_allowed",
        "real_money_execution_allowed",
    }
    if set(request) != expected_fields:
        raise ManualRollbackError("Rollback request schema mismatch.")
    if request["request_version"] != ROLLBACK_REQUEST_VERSION:
        raise ManualRollbackError("Rollback request version mismatch.")
    if request["status"] != ROLLBACK_REQUEST_STATUS_AUTHORIZED:
        raise ManualRollbackError("Rollback request is not authorized.")
    if request["manual_gate_version"] != MANUAL_ROLLBACK_GATE_VERSION:
        raise ManualRollbackError("Manual rollback gate version mismatch.")

    rollback_request_id = _require_string(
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
    if rollback_request_id != f"rollback_request_{promotion_request_id}":
        raise ManualRollbackError("Rollback request ID mismatch.")

    for field in (
        "manual_approval_received",
        "requires_manual_execution",
    ):
        if request.get(field) is not True:
            raise ManualRollbackError(f"{field} must be true.")

    for field in (
        "automatic_execution",
        "champion_mutation_performed",
        "rollback_executed",
        "automatic_rollback_allowed",
        "automatic_champion_promotion_allowed",
        "unattended_promotion_allowed",
        "real_money_execution_allowed",
    ):
        if request.get(field) is not False:
            raise ManualRollbackError(f"{field} must be false.")

    snapshot, source, target = _load_bound_snapshot(
        promotion_request_id=promotion_request_id,
        snapshot_record_hash=snapshot_record_hash,
        snapshot_path=snapshot_path,
    )

    expected = {
        "from_champion_version": target["champion_version"],
        "to_champion_version": source["champion_version"],
        "from_parameters_fingerprint": target["parameters_fingerprint"],
        "to_parameters_fingerprint": source["parameters_fingerprint"],
    }
    for field, value in expected.items():
        if request.get(field) != value:
            raise ManualRollbackError(
                f"Rollback request {field} does not match snapshot."
            )

    return deepcopy(request), snapshot, source, target


def _state_hash(state: dict[str, Any]) -> str:
    payload = dict(state)
    payload.pop("state_hash", None)
    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _build_recovery_state(
    *,
    request: dict[str, Any],
    source: dict[str, Any],
    target: dict[str, Any],
    status: str,
) -> dict[str, Any]:
    if status not in ROLLBACK_RECOVERY_STATUSES:
        raise ManualRollbackError("Invalid rollback recovery status.")
    state = {
        "recovery_version": ROLLBACK_RECOVERY_VERSION,
        "status": status,
        "rollback_request_id": request["rollback_request_id"],
        "promotion_request_id": request["promotion_request_id"],
        "snapshot_record_hash": request["snapshot_record_hash"],
        "from_champion": deepcopy(target),
        "to_champion": deepcopy(source),
        "rollback_request": deepcopy(request),
        "updated_at": _now(),
        "automatic_rollback_allowed": False,
        "real_money_execution_allowed": False,
    }
    state["state_hash"] = _state_hash(state)
    return state


def _validate_recovery_state(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ManualRollbackError("Rollback recovery state must be a mapping.")
    expected_fields = {
        "recovery_version",
        "status",
        "rollback_request_id",
        "promotion_request_id",
        "snapshot_record_hash",
        "from_champion",
        "to_champion",
        "rollback_request",
        "updated_at",
        "automatic_rollback_allowed",
        "real_money_execution_allowed",
        "state_hash",
    }
    if set(value) != expected_fields:
        raise ManualRollbackError("Rollback recovery state schema mismatch.")
    if value["recovery_version"] != ROLLBACK_RECOVERY_VERSION:
        raise ManualRollbackError("Rollback recovery version mismatch.")
    if value["status"] not in ROLLBACK_RECOVERY_STATUSES:
        raise ManualRollbackError("Rollback recovery status is invalid.")
    if value["automatic_rollback_allowed"] is not False:
        raise ManualRollbackError("Recovery state permits automatic rollback.")
    if value["real_money_execution_allowed"] is not False:
        raise ManualRollbackError("Recovery state permits real-money execution.")
    _validated_champion(value["from_champion"], "recovery source Champion")
    _validated_champion(value["to_champion"], "recovery target Champion")
    if value["state_hash"] != _state_hash(value):
        raise ManualRollbackError("Rollback recovery integrity check failed.")
    return deepcopy(value)


def _load_recovery_state(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ManualRollbackError(
            "Rollback recovery state could not be loaded."
        ) from exc
    return _validate_recovery_state(value)


def _write_recovery_state(state: dict[str, Any], path: Path) -> None:
    validated = _validate_recovery_state(state)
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
        _validate_recovery_state(staged)
        if staged != validated:
            raise ManualRollbackError(
                "Staged rollback recovery state mismatch."
            )
        os.replace(temp_path, path)
        temp_path = None
        if _load_recovery_state(path) != validated:
            raise ManualRollbackError(
                "Persisted rollback recovery state mismatch."
            )
    except ManualRollbackError:
        raise
    except (OSError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise ManualRollbackError(
            "Rollback recovery state could not be persisted."
        ) from exc
    finally:
        if temp_path is not None and temp_path.exists():
            try:
                temp_path.unlink()
            except OSError:
                pass


def _paths_for_champion(
    champion_path: Path,
    snapshot_path: Path | None,
    audit_path: Path | None,
    recovery_path: Path | None,
) -> tuple[Path, Path, Path]:
    champion = Path(champion_path)
    if snapshot_path is None:
        snapshot_path = (
            Path(ROLLBACK_SNAPSHOT_HISTORY_PATH)
            if champion == Path(CHAMPION_CONFIG_PATH)
            else champion.with_name(Path(ROLLBACK_SNAPSHOT_HISTORY_PATH).name)
        )
    if audit_path is None:
        audit_path = (
            Path(ROLLBACK_AUDIT_PATH)
            if champion == Path(CHAMPION_CONFIG_PATH)
            else champion.with_name(Path(ROLLBACK_AUDIT_PATH).name)
        )
    if recovery_path is None:
        recovery_path = (
            Path(ROLLBACK_RECOVERY_PATH)
            if champion == Path(CHAMPION_CONFIG_PATH)
            else champion.with_name(Path(ROLLBACK_RECOVERY_PATH).name)
        )
    return Path(snapshot_path), Path(audit_path), Path(recovery_path)


def _audit_matches_request(
    audit: dict[str, Any],
    request: dict[str, Any],
    source: dict[str, Any],
    target: dict[str, Any],
) -> bool:
    return (
        audit.get("rollback_request_id") == request["rollback_request_id"]
        and audit.get("promotion_request_id") == request["promotion_request_id"]
        and audit.get("snapshot_record_hash") == request["snapshot_record_hash"]
        and audit.get("from_champion_version") == target["champion_version"]
        and audit.get("to_champion_version") == source["champion_version"]
        and audit.get("from_parameters_fingerprint")
        == target["parameters_fingerprint"]
        and audit.get("to_parameters_fingerprint")
        == source["parameters_fingerprint"]
    )


def execute_manual_rollback(
    *,
    rollback_request: dict[str, Any],
    champion_path: Path = CHAMPION_CONFIG_PATH,
    snapshot_path: Path | None = None,
    audit_path: Path | None = None,
    recovery_path: Path | None = None,
) -> dict[str, Any]:
    """Execute one explicitly authorized, snapshot-bound Champion rollback."""
    _require_global_safety()

    snapshot_path, audit_path, recovery_path = _paths_for_champion(
        Path(champion_path),
        snapshot_path,
        audit_path,
        recovery_path,
    )
    request, snapshot, source, target = _validate_request(
        rollback_request,
        snapshot_path=snapshot_path,
    )

    current = load_champion_config(champion_path)
    if current is None:
        raise ManualRollbackError("Canonical Champion is missing.")
    current = _validated_champion(current, "canonical Champion")

    try:
        audit = find_rollback_audit_record(
            request["rollback_request_id"],
            path=audit_path,
        )
    except RollbackAuditError as exc:
        raise ManualRollbackError(
            "Rollback audit history cannot be trusted."
        ) from exc

    recovery = _load_recovery_state(recovery_path)

    if audit is not None:
        if not _audit_matches_request(audit, request, source, target):
            raise ManualRollbackError(
                "Existing rollback audit conflicts with request."
            )
        if not _champions_equal(current, source):
            raise ManualRollbackError(
                "Rollback audit exists but canonical Champion is not restored."
            )
        if recovery is not None and (
            recovery["rollback_request_id"] == request["rollback_request_id"]
            and recovery["status"] != ROLLBACK_RECOVERY_COMPLETED
        ):
            completed = _build_recovery_state(
                request=request,
                source=source,
                target=target,
                status=ROLLBACK_RECOVERY_COMPLETED,
            )
            _write_recovery_state(completed, recovery_path)
        return {
            "executor_version": ROLLBACK_EXECUTOR_VERSION,
            "rollback_request_id": request["rollback_request_id"],
            "promotion_request_id": request["promotion_request_id"],
            "previous_champion": deepcopy(target),
            "restored_champion": deepcopy(source),
            "rollback_executed": True,
            "champion_mutation_performed": False,
            "idempotent_replay": True,
            "recovery_performed": False,
            "audit_record": deepcopy(audit),
            "automatic_rollback_allowed": False,
            "real_money_execution_allowed": False,
        }

    if recovery is not None:
        if (
            recovery["status"] != ROLLBACK_RECOVERY_COMPLETED
            and recovery["rollback_request_id"] != request["rollback_request_id"]
        ):
            raise ManualRollbackError(
                "Another rollback recovery transaction is unfinished."
            )
        if recovery["rollback_request_id"] == request["rollback_request_id"]:
            if (
                recovery["promotion_request_id"] != request["promotion_request_id"]
                or recovery["snapshot_record_hash"]
                != request["snapshot_record_hash"]
                or recovery["from_champion"] != target
                or recovery["to_champion"] != source
                or recovery["rollback_request"] != request
            ):
                raise ManualRollbackError(
                    "Rollback recovery state conflicts with request."
                )

    if _champions_equal(current, source):
        if (
            recovery is None
            or recovery["rollback_request_id"] != request["rollback_request_id"]
            or recovery["status"] != ROLLBACK_RECOVERY_COMMITTING
        ):
            raise ManualRollbackError(
                "Canonical Champion already matches rollback target without "
                "a recoverable COMMITTING journal."
            )
        try:
            audit = append_rollback_audit_record(
                previous_champion=target,
                restored_champion=source,
                rollback_request=request,
                path=audit_path,
            )
        except RollbackAuditError as exc:
            raise ManualRollbackError(
                "Rollback recovery could not persist audit."
            ) from exc
        completed = _build_recovery_state(
            request=request,
            source=source,
            target=target,
            status=ROLLBACK_RECOVERY_COMPLETED,
        )
        _write_recovery_state(completed, recovery_path)
        return {
            "executor_version": ROLLBACK_EXECUTOR_VERSION,
            "rollback_request_id": request["rollback_request_id"],
            "promotion_request_id": request["promotion_request_id"],
            "previous_champion": deepcopy(target),
            "restored_champion": deepcopy(source),
            "rollback_executed": True,
            "champion_mutation_performed": False,
            "idempotent_replay": True,
            "recovery_performed": True,
            "audit_record": deepcopy(audit),
            "automatic_rollback_allowed": False,
            "real_money_execution_allowed": False,
        }

    if not _champions_equal(current, target):
        raise ManualRollbackError(
            "Canonical Champion is stale relative to the rollback snapshot."
        )

    if recovery is None or recovery["status"] == ROLLBACK_RECOVERY_COMPLETED:
        prepared = _build_recovery_state(
            request=request,
            source=source,
            target=target,
            status=ROLLBACK_RECOVERY_PREPARED,
        )
        _write_recovery_state(prepared, recovery_path)

    committing = _build_recovery_state(
        request=request,
        source=source,
        target=target,
        status=ROLLBACK_RECOVERY_COMMITTING,
    )
    _write_recovery_state(committing, recovery_path)

    try:
        restored = replace_champion_config_atomically(
            expected_champion_version=target["champion_version"],
            expected_parameters_fingerprint=target["parameters_fingerprint"],
            champion_version=source["champion_version"],
            parameters=source["parameters"],
            path=champion_path,
        )
    except ChampionConfigStoreError as exc:
        raise ManualRollbackError(
            "Atomic Champion rollback failed."
        ) from exc

    if restored != source:
        raise ManualRollbackError(
            "Atomic rollback produced an unexpected Champion."
        )

    try:
        audit = append_rollback_audit_record(
            previous_champion=target,
            restored_champion=restored,
            rollback_request=request,
            path=audit_path,
        )
    except RollbackAuditError as exc:
        raise ManualRollbackError(
            "Champion restored but rollback audit persistence failed; "
            "restart recovery is required."
        ) from exc

    completed = _build_recovery_state(
        request=request,
        source=source,
        target=target,
        status=ROLLBACK_RECOVERY_COMPLETED,
    )
    _write_recovery_state(completed, recovery_path)

    return {
        "executor_version": ROLLBACK_EXECUTOR_VERSION,
        "rollback_request_id": request["rollback_request_id"],
        "promotion_request_id": request["promotion_request_id"],
        "previous_champion": deepcopy(target),
        "restored_champion": deepcopy(restored),
        "rollback_executed": True,
        "champion_mutation_performed": True,
        "idempotent_replay": False,
        "recovery_performed": False,
        "audit_record": deepcopy(audit),
        "snapshot_record_hash": snapshot["record_hash"],
        "automatic_rollback_allowed": False,
        "automatic_champion_promotion_allowed": False,
        "unattended_promotion_allowed": False,
        "real_money_execution_allowed": False,
    }
