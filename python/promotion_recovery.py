"""Durable Phase 5 Champion-promotion crash recovery journal."""

from __future__ import annotations
from python.champion_versioning import resolve_promotion_target_version

from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import tempfile
from typing import Any

from python.champion_config_store import (
    ChampionConfigStoreError,
    build_parameter_fingerprint,
    validate_champion_config,
)
from python.champion_promotion_contract import (
    PROMOTION_TX_COMMITTING,
    PROMOTION_TX_COMPLETED,
    PROMOTION_TX_PREPARED,
    PROMOTION_TX_RECOVERY_REQUIRED,
    is_valid_promotion_transition,
)
from python.manual_promotion import (
    MANUAL_PROMOTION_GATE_VERSION,
)
from python.promotion_audit import (
    PROMOTION_AUDIT_PATH,
    PromotionAuditError,
    append_promotion_audit_record,
    load_promotion_audit_history,
)
from python.promotion_request import (
    PROMOTION_REQUEST_STATUS_AUTHORIZED,
    PROMOTION_REQUEST_VERSION,
)
from python.storage_paths import data_path


PROMOTION_RECOVERY_VERSION = "promotion_recovery_v1"

PROMOTION_RECOVERY_PATH = data_path(
    "promotion_recovery_state.json"
)

RECOVERY_STATUSES = frozenset(
    {
        PROMOTION_TX_PREPARED,
        PROMOTION_TX_COMMITTING,
        PROMOTION_TX_RECOVERY_REQUIRED,
        PROMOTION_TX_COMPLETED,
    }
)


class PromotionRecoveryError(RuntimeError):
    """Raised when recovery state cannot be trusted."""


def _now() -> str:
    return datetime.now(
        timezone.utc
    ).isoformat()


def _require_mapping(
    value: Any,
    label: str,
) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise PromotionRecoveryError(
            f"{label} must be a mapping."
        )

    return value


def _require_string(
    value: Any,
    label: str,
) -> str:
    if (
        not isinstance(value, str)
        or not value.strip()
    ):
        raise PromotionRecoveryError(
            f"{label} must be a non-empty string."
        )

    return value


def _validate_request(
    request: dict[str, Any],
) -> None:
    _require_string(
        request.get("request_id"),
        "promotion_request.request_id",
    )
    _require_string(
        request.get("test_id"),
        "promotion_request.test_id",
    )
    _require_string(
        request.get("proposal_id"),
        "promotion_request.proposal_id",
    )
    _require_string(
        request.get("from_champion_version"),
        "promotion_request.from_champion_version",
    )
    _require_string(
        request.get("candidate_version"),
        "promotion_request.candidate_version",
    )

    if (
        request.get("request_version")
        != PROMOTION_REQUEST_VERSION
    ):
        raise PromotionRecoveryError(
            "Promotion request version mismatch."
        )

    if (
        request.get("status")
        != PROMOTION_REQUEST_STATUS_AUTHORIZED
    ):
        raise PromotionRecoveryError(
            "Promotion request is not authorized."
        )

    if (
        request.get("manual_gate_version")
        != MANUAL_PROMOTION_GATE_VERSION
    ):
        raise PromotionRecoveryError(
            "Manual promotion gate version mismatch."
        )

    if (
        request.get("manual_approval_received")
        is not True
    ):
        raise PromotionRecoveryError(
            "Manual approval is required."
        )

    if (
        request.get("requires_manual_execution")
        is not True
    ):
        raise PromotionRecoveryError(
            "Manual execution must remain required."
        )

    if (
        request.get("automatic_execution")
        is not False
    ):
        raise PromotionRecoveryError(
            "Automatic execution is prohibited."
        )

    for field in (
        "automatic_champion_promotion_allowed",
        "unattended_promotion_allowed",
        "real_money_execution_allowed",
        "automatic_rollback_allowed",
        "champion_mutation_performed",
        "transaction_executed",
        "rollback_executed",
    ):
        if request.get(field) is not False:
            raise PromotionRecoveryError(
                f"{field} must remain false."
            )


def _validated_champion(
    value: Any,
    label: str,
) -> dict[str, Any]:
    record = _require_mapping(
        value,
        label,
    )

    try:
        validate_champion_config(
            record
        )
    except ChampionConfigStoreError as exc:
        raise PromotionRecoveryError(
            f"{label} is invalid."
        ) from exc

    return deepcopy(record)


def _champions_equal(
    left: dict[str, Any],
    right: dict[str, Any],
) -> bool:
    return (
        left.get("champion_version")
        == right.get("champion_version")
        and left.get("parameters")
        == right.get("parameters")
        and left.get("parameters_fingerprint")
        == right.get("parameters_fingerprint")
    )


def _validate_request_against_champions(
    request: dict[str, Any],
    source: dict[str, Any],
    target: dict[str, Any],
) -> None:
    if (
        request.get("from_champion_version")
        != source["champion_version"]
    ):
        raise PromotionRecoveryError(
            "Recovery source Champion version "
            "does not match promotion request."
        )

    if (
        resolve_promotion_target_version(
            request
        )
        != target["champion_version"]
    ):
        raise PromotionRecoveryError(
            "Recovery target Champion version "
            "does not match promotion request."
        )

    if (
        request.get("from_parameters")
        != source["parameters"]
    ):
        raise PromotionRecoveryError(
            "Recovery source parameters "
            "do not match promotion request."
        )

    if (
        request.get("candidate_parameters")
        != target["parameters"]
    ):
        raise PromotionRecoveryError(
            "Recovery target parameters "
            "do not match promotion request."
        )

    if (
        request.get("from_parameters_fingerprint")
        != source["parameters_fingerprint"]
    ):
        raise PromotionRecoveryError(
            "Recovery source fingerprint mismatch."
        )

    if (
        request.get("candidate_parameters_fingerprint")
        != target["parameters_fingerprint"]
    ):
        raise PromotionRecoveryError(
            "Recovery target fingerprint mismatch."
        )

    try:
        calculated_source_fingerprint = (
            build_parameter_fingerprint(
                request["from_parameters"]
            )
        )

        calculated_target_fingerprint = (
            build_parameter_fingerprint(
                request["candidate_parameters"]
            )
        )

    except ChampionConfigStoreError as exc:
        raise PromotionRecoveryError(
            "Recovery parameter snapshot is invalid."
        ) from exc

    if (
        calculated_source_fingerprint
        != source["parameters_fingerprint"]
    ):
        raise PromotionRecoveryError(
            "Recovery source parameter integrity failed."
        )

    if (
        calculated_target_fingerprint
        != target["parameters_fingerprint"]
    ):
        raise PromotionRecoveryError(
            "Recovery target parameter integrity failed."
        )


def _hash_record(
    record: dict[str, Any],
) -> str:
    payload = deepcopy(record)
    payload.pop(
        "record_hash",
        None,
    )

    try:
        encoded = json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise PromotionRecoveryError(
            "Recovery state is not canonical JSON."
        ) from exc

    return hashlib.sha256(
        encoded
    ).hexdigest()


def build_promotion_recovery_state(
    *,
    previous_champion: dict[str, Any],
    new_champion: dict[str, Any],
    promotion_request: dict[str, Any],
    status: str = PROMOTION_TX_PREPARED,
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
    request = deepcopy(
        _require_mapping(
            promotion_request,
            "promotion_request",
        )
    )

    _validate_request(
        request
    )
    _validate_request_against_champions(
        request,
        source,
        target,
    )

    if status not in RECOVERY_STATUSES:
        raise PromotionRecoveryError(
            "Invalid recovery status."
        )

    timestamp = (
        created_at
        if created_at is not None
        else _now()
    )

    record = {
        "recovery_version": (
            PROMOTION_RECOVERY_VERSION
        ),
        "status": status,
        "request_id": request["request_id"],
        "test_id": request["test_id"],
        "proposal_id": request["proposal_id"],
        "source_champion": source,
        "target_champion": target,
        "promotion_request": request,
        "created_at": timestamp,
        "updated_at": timestamp,
        "automatic_champion_promotion_allowed": False,
        "unattended_promotion_allowed": False,
        "real_money_execution_allowed": False,
        "automatic_rollback_allowed": False,
        "record_hash": "",
    }

    record["record_hash"] = (
        _hash_record(
            record
        )
    )

    validate_promotion_recovery_state(
        record
    )

    return record


def validate_promotion_recovery_state(
    record: Any,
) -> dict[str, Any]:
    state = _require_mapping(
        record,
        "recovery_state",
    )

    required = {
        "recovery_version",
        "status",
        "request_id",
        "test_id",
        "proposal_id",
        "source_champion",
        "target_champion",
        "promotion_request",
        "created_at",
        "updated_at",
        "automatic_champion_promotion_allowed",
        "unattended_promotion_allowed",
        "real_money_execution_allowed",
        "automatic_rollback_allowed",
        "record_hash",
    }

    if set(state) != required:
        raise PromotionRecoveryError(
            "Recovery state schema mismatch."
        )

    if (
        state["recovery_version"]
        != PROMOTION_RECOVERY_VERSION
    ):
        raise PromotionRecoveryError(
            "Recovery version mismatch."
        )

    if state["status"] not in RECOVERY_STATUSES:
        raise PromotionRecoveryError(
            "Unknown recovery status."
        )

    for field in (
        "request_id",
        "test_id",
        "proposal_id",
        "created_at",
        "updated_at",
        "record_hash",
    ):
        _require_string(
            state.get(field),
            f"recovery_state.{field}",
        )

    if (
        len(state["record_hash"]) != 64
        or any(
            char not in "0123456789abcdef"
            for char in state["record_hash"]
        )
    ):
        raise PromotionRecoveryError(
            "Recovery hash format is invalid."
        )

    for field in (
        "automatic_champion_promotion_allowed",
        "unattended_promotion_allowed",
        "real_money_execution_allowed",
        "automatic_rollback_allowed",
    ):
        if state[field] is not False:
            raise PromotionRecoveryError(
                f"Unsafe recovery flag enabled: {field}"
            )

    source = _validated_champion(
        state["source_champion"],
        "recovery_state.source_champion",
    )
    target = _validated_champion(
        state["target_champion"],
        "recovery_state.target_champion",
    )

    request = _require_mapping(
        state["promotion_request"],
        "recovery_state.promotion_request",
    )

    _validate_request(
        request
    )
    _validate_request_against_champions(
        request,
        source,
        target,
    )

    if state["request_id"] != request["request_id"]:
        raise PromotionRecoveryError(
            "Recovery request ID mismatch."
        )

    if state["test_id"] != request["test_id"]:
        raise PromotionRecoveryError(
            "Recovery test ID mismatch."
        )

    if state["proposal_id"] != request["proposal_id"]:
        raise PromotionRecoveryError(
            "Recovery proposal ID mismatch."
        )

    expected_hash = _hash_record(
        state
    )

    if state["record_hash"] != expected_hash:
        raise PromotionRecoveryError(
            "Recovery state integrity check failed."
        )

    return deepcopy(state)


def load_promotion_recovery_state(
    path: Path = PROMOTION_RECOVERY_PATH,
) -> dict[str, Any] | None:
    recovery_path = Path(
        path
    )

    if not recovery_path.exists():
        return None

    try:
        with recovery_path.open(
            "r",
            encoding="utf-8-sig",
        ) as handle:
            raw = json.load(
                handle
            )
    except (
        OSError,
        json.JSONDecodeError,
    ) as exc:
        raise PromotionRecoveryError(
            "Recovery state could not be loaded."
        ) from exc

    return validate_promotion_recovery_state(
        raw
    )


def _atomic_write_recovery_state(
    record: dict[str, Any],
    path: Path,
) -> None:
    recovery_path = Path(
        path
    )

    validate_promotion_recovery_state(
        record
    )

    recovery_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=recovery_path.parent,
            prefix=(
                f".{recovery_path.name}."
            ),
            suffix=".tmp",
            delete=False,
        ) as handle:
            temp_path = Path(
                handle.name
            )

            json.dump(
                record,
                handle,
                indent=2,
                sort_keys=True,
                allow_nan=False,
            )
            handle.write("\n")
            handle.flush()
            os.fsync(
                handle.fileno()
            )

        with temp_path.open(
            "r",
            encoding="utf-8",
        ) as handle:
            staged = json.load(
                handle
            )

        validate_promotion_recovery_state(
            staged
        )

        if staged != record:
            raise PromotionRecoveryError(
                "Staged recovery verification failed."
            )

        os.replace(
            temp_path,
            recovery_path,
        )
        temp_path = None

    except PromotionRecoveryError:
        raise

    except (
        OSError,
        TypeError,
        ValueError,
        json.JSONDecodeError,
    ) as exc:
        raise PromotionRecoveryError(
            "Atomic recovery-state write failed."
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


def prepare_promotion_recovery_intent(
    *,
    previous_champion: dict[str, Any],
    new_champion: dict[str, Any],
    promotion_request: dict[str, Any],
    path: Path = PROMOTION_RECOVERY_PATH,
) -> dict[str, Any]:
    candidate = build_promotion_recovery_state(
        previous_champion=previous_champion,
        new_champion=new_champion,
        promotion_request=promotion_request,
        status=PROMOTION_TX_PREPARED,
    )

    existing = load_promotion_recovery_state(
        path
    )

    if existing is not None:
        if (
            existing["status"]
            != PROMOTION_TX_COMPLETED
        ):
            same_transaction = (
                existing["request_id"]
                == candidate["request_id"]
                and existing["source_champion"]
                == candidate["source_champion"]
                and existing["target_champion"]
                == candidate["target_champion"]
                and existing["promotion_request"]
                == candidate["promotion_request"]
            )

            if not same_transaction:
                raise PromotionRecoveryError(
                    "Another unfinished promotion "
                    "recovery transaction exists."
                )

            return existing

        if (
            existing["request_id"]
            == candidate["request_id"]
        ):
            raise PromotionRecoveryError(
                "Completed recovery transaction "
                "cannot be prepared again."
            )

    _atomic_write_recovery_state(
        candidate,
        Path(path),
    )

    persisted = load_promotion_recovery_state(
        path
    )

    if persisted != candidate:
        raise PromotionRecoveryError(
            "Persisted recovery intent verification failed."
        )

    return persisted


def _set_recovery_status(
    *,
    request_id: str,
    status: str,
    path: Path,
) -> dict[str, Any]:
    state = load_promotion_recovery_state(
        path
    )

    if state is None:
        raise PromotionRecoveryError(
            "Recovery state is missing."
        )

    if state["request_id"] != request_id:
        raise PromotionRecoveryError(
            "Recovery request ID does not match."
        )

    current_status = state["status"]

    if not is_valid_promotion_transition(
        current_status,
        status,
    ):
        raise PromotionRecoveryError(
            "Invalid recovery state transition: "
            f"{current_status} -> {status}"
        )

    updated = deepcopy(
        state
    )
    updated["status"] = status
    updated["updated_at"] = _now()
    updated["record_hash"] = ""
    updated["record_hash"] = (
        _hash_record(
            updated
        )
    )

    validate_promotion_recovery_state(
        updated
    )

    _atomic_write_recovery_state(
        updated,
        Path(path),
    )

    return load_promotion_recovery_state(
        path
    )


def mark_promotion_recovery_committing(
    *,
    request_id: str,
    path: Path = PROMOTION_RECOVERY_PATH,
) -> dict[str, Any]:
    return _set_recovery_status(
        request_id=request_id,
        status=PROMOTION_TX_COMMITTING,
        path=path,
    )


def mark_promotion_recovery_completed(
    *,
    request_id: str,
    path: Path = PROMOTION_RECOVERY_PATH,
) -> dict[str, Any]:
    state = load_promotion_recovery_state(
        path
    )

    if state is None:
        raise PromotionRecoveryError(
            "Recovery state is missing."
        )

    if state["request_id"] != request_id:
        raise PromotionRecoveryError(
            "Recovery request ID does not match."
        )

    if state["status"] == PROMOTION_TX_COMPLETED:
        return state

    return _set_recovery_status(
        request_id=request_id,
        status=PROMOTION_TX_COMPLETED,
        path=path,
    )


def _audit_matches_state(
    audit_record: dict[str, Any],
    state: dict[str, Any],
) -> bool:
    source = state["source_champion"]
    target = state["target_champion"]
    request = state["promotion_request"]

    return (
        audit_record.get("request_id")
        == request["request_id"]
        and audit_record.get("request_version")
        == request["request_version"]
        and audit_record.get("test_id")
        == request["test_id"]
        and audit_record.get("proposal_id")
        == request["proposal_id"]
        and audit_record.get("from_champion_version")
        == source["champion_version"]
        and audit_record.get("to_champion_version")
        == target["champion_version"]
        and audit_record.get("from_parameters")
        == source["parameters"]
        and audit_record.get("to_parameters")
        == target["parameters"]
        and audit_record.get(
            "from_parameters_fingerprint"
        )
        == source["parameters_fingerprint"]
        and audit_record.get(
            "to_parameters_fingerprint"
        )
        == target["parameters_fingerprint"]
    )


def recover_interrupted_promotion(
    *,
    current_champion: dict[str, Any],
    promotion_request: dict[str, Any],
    audit_path: Path = PROMOTION_AUDIT_PATH,
    recovery_path: Path = PROMOTION_RECOVERY_PATH,
) -> dict[str, Any]:
    """Reconcile an interrupted transaction without mutating Champion."""

    champion = _validated_champion(
        current_champion,
        "current_champion",
    )
    request = deepcopy(
        _require_mapping(
            promotion_request,
            "promotion_request",
        )
    )

    _validate_request(
        request
    )

    state = load_promotion_recovery_state(
        recovery_path
    )

    base_result = {
        "recovery_version": (
            PROMOTION_RECOVERY_VERSION
        ),
        "recovery_detected": False,
        "recovery_performed": False,
        "restart_retry_safe": True,
        "audit_record_appended": False,
        "champion_mutation_performed": False,
        "rollback_executed": False,
        "automatic_champion_promotion_allowed": False,
        "unattended_promotion_allowed": False,
        "real_money_execution_allowed": False,
        "automatic_rollback_allowed": False,
    }

    if state is None:
        return base_result

    if state["request_id"] != request["request_id"]:
        if state["status"] == PROMOTION_TX_COMPLETED:
            return base_result

        raise PromotionRecoveryError(
            "A different unfinished promotion "
            "recovery transaction exists."
        )

    if state["promotion_request"] != request:
        raise PromotionRecoveryError(
            "Promotion request conflicts with "
            "persisted recovery intent."
        )

    source = state["source_champion"]
    target = state["target_champion"]

    is_source = _champions_equal(
        champion,
        source,
    )
    is_target = _champions_equal(
        champion,
        target,
    )

    if not is_source and not is_target:
        raise PromotionRecoveryError(
            "Canonical Champion matches neither "
            "the recovery source nor target."
        )

    try:
        history = load_promotion_audit_history(
            audit_path
        )
    except PromotionAuditError as exc:
        raise PromotionRecoveryError(
            "Promotion audit history failed "
            "integrity validation during recovery."
        ) from exc

    matches = [
        item
        for item in history
        if item.get("request_id")
        == request["request_id"]
    ]

    if len(matches) > 1:
        raise PromotionRecoveryError(
            "Multiple audit records exist for "
            "the recovery request."
        )

    if matches:
        audit_record = matches[0]

        if not is_target:
            raise PromotionRecoveryError(
                "Audit says promotion completed but "
                "canonical Champion is not target."
            )

        if not _audit_matches_state(
            audit_record,
            state,
        ):
            raise PromotionRecoveryError(
                "Audit record conflicts with "
                "persisted recovery intent."
            )

        performed = False

        if state["status"] != PROMOTION_TX_COMPLETED:
            mark_promotion_recovery_completed(
                request_id=request["request_id"],
                path=recovery_path,
            )
            performed = True

        result = deepcopy(
            base_result
        )
        result.update(
            {
                "recovery_detected": True,
                "recovery_performed": performed,
                "restart_retry_safe": True,
                "audit_record": deepcopy(
                    audit_record
                ),
            }
        )

        return result

    if is_source:
        if state["status"] == PROMOTION_TX_COMPLETED:
            raise PromotionRecoveryError(
                "Recovery state says completed but "
                "Champion and audit show no commit."
            )

        result = deepcopy(
            base_result
        )
        result.update(
            {
                "recovery_detected": True,
                "restart_retry_safe": True,
                "audit_record": None,
            }
        )

        return result

    # Target Champion is already canonical but audit is missing.
    # Repair only the audit trail. Never write Champion here.
    try:
        audit_record = append_promotion_audit_record(
            previous_champion=source,
            new_champion=target,
            promotion_request=(
                state["promotion_request"]
            ),
            path=audit_path,
        )
    except PromotionAuditError as exc:
        raise PromotionRecoveryError(
            "Interrupted promotion audit "
            "reconciliation failed."
        ) from exc

    mark_promotion_recovery_completed(
        request_id=request["request_id"],
        path=recovery_path,
    )

    result = deepcopy(
        base_result
    )
    result.update(
        {
            "recovery_detected": True,
            "recovery_performed": True,
            "restart_retry_safe": True,
            "audit_record_appended": True,
            "audit_record": deepcopy(
                audit_record
            ),
        }
    )

    return result
