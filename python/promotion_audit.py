"""Phase 5 immutable Champion promotion audit history."""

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
    PROMOTION_TX_COMPLETED,
)
from python.storage_paths import data_path


PROMOTION_AUDIT_VERSION = "promotion_audit_v1"

PROMOTION_AUDIT_PATH = data_path(
    "promotion_audit_history.json"
)

PROMOTION_AUDIT_GENESIS_HASH = "0" * 64


class PromotionAuditError(RuntimeError):
    """Raised when promotion audit integrity or persistence fails."""


def _require_mapping(
    value: Any,
    field_name: str,
) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise PromotionAuditError(
            f"{field_name} must be a dictionary."
        )

    return value


def _require_nonempty_string(
    value: Any,
    field_name: str,
) -> str:
    if (
        not isinstance(value, str)
        or not value.strip()
    ):
        raise PromotionAuditError(
            f"{field_name} must be a non-empty string."
        )

    return value


def _record_hash(
    record: dict[str, Any],
) -> str:
    payload = dict(record)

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

    except (
        TypeError,
        ValueError,
    ) as exc:
        raise PromotionAuditError(
            "Promotion audit record is not canonical JSON."
        ) from exc

    return hashlib.sha256(
        encoded
    ).hexdigest()


def _event_id(
    promotion_request: dict[str, Any],
) -> str:
    request_id = _require_nonempty_string(
        promotion_request.get(
            "request_id"
        ),
        "request_id",
    )

    return (
        f"promotion_audit_{request_id}"
    )


def build_promotion_audit_record(
    *,
    previous_champion: dict[str, Any],
    new_champion: dict[str, Any],
    promotion_request: dict[str, Any],
    previous_record_hash: str,
    recorded_at: str | None = None,
) -> dict[str, Any]:
    previous = _require_mapping(
        previous_champion,
        "previous_champion",
    )

    new = _require_mapping(
        new_champion,
        "new_champion",
    )

    request = _require_mapping(
        promotion_request,
        "promotion_request",
    )

    try:
        validate_champion_config(
            previous
        )

        validate_champion_config(
            new
        )

    except Exception as exc:
        raise PromotionAuditError(
            "Champion configuration failed "
            "audit validation."
        ) from exc

    if (
        not isinstance(
            previous_record_hash,
            str,
        )
        or len(previous_record_hash) != 64
    ):
        raise PromotionAuditError(
            "previous_record_hash must be "
            "a 64-character hash."
        )

    if (
        request.get(
            "from_champion_version"
        )
        != previous[
            "champion_version"
        ]
    ):
        raise PromotionAuditError(
            "Audit request does not match "
            "previous Champion."
        )

    if (
        resolve_promotion_target_version(
            request
        )
        != new[
            "champion_version"
        ]
    ):
        raise PromotionAuditError(
            "Audit request does not match "
            "promoted Champion."
        )

    if (
        request.get(
            "from_parameters_fingerprint"
        )
        != previous[
            "parameters_fingerprint"
        ]
    ):
        raise PromotionAuditError(
            "Previous Champion fingerprint mismatch."
        )

    if (
        request.get(
            "candidate_parameters_fingerprint"
        )
        != new[
            "parameters_fingerprint"
        ]
    ):
        raise PromotionAuditError(
            "Promoted Champion fingerprint mismatch."
        )

    if (
        request.get(
            "manual_approval_received"
        )
        is not True
    ):
        raise PromotionAuditError(
            "Manual approval is required for audit."
        )

    if (
        request.get(
            "requires_manual_execution"
        )
        is not True
    ):
        raise PromotionAuditError(
            "Manual execution requirement is missing."
        )

    false_fields = (
        "automatic_execution",
        "automatic_champion_promotion_allowed",
        "unattended_promotion_allowed",
        "real_money_execution_allowed",
        "automatic_rollback_allowed",
    )

    for field in false_fields:
        if request.get(field) is not False:
            raise PromotionAuditError(
                f"Unsafe audit field enabled: {field}"
            )

    timestamp = (
        datetime.now(
            timezone.utc
        ).isoformat()
        if recorded_at is None
        else recorded_at
    )

    try:
        parsed_timestamp = (
            datetime.fromisoformat(
                timestamp
            )
        )

    except (
        TypeError,
        ValueError,
    ) as exc:
        raise PromotionAuditError(
            "recorded_at must be ISO-8601."
        ) from exc

    if parsed_timestamp.tzinfo is None:
        raise PromotionAuditError(
            "recorded_at must include a timezone."
        )

    record = {
        "audit_version": (
            PROMOTION_AUDIT_VERSION
        ),
        "event_id": (
            _event_id(request)
        ),
        "recorded_at": timestamp,
        "request_id": (
            _require_nonempty_string(
                request.get(
                    "request_id"
                ),
                "request_id",
            )
        ),
        "request_version": (
            _require_nonempty_string(
                request.get(
                    "request_version"
                ),
                "request_version",
            )
        ),
        "test_id": (
            _require_nonempty_string(
                request.get(
                    "test_id"
                ),
                "test_id",
            )
        ),
        "proposal_id": (
            _require_nonempty_string(
                request.get(
                    "proposal_id"
                ),
                "proposal_id",
            )
        ),
        "transaction_status": (
            PROMOTION_TX_COMPLETED
        ),
        "from_champion_version": (
            previous[
                "champion_version"
            ]
        ),
        "to_champion_version": (
            new[
                "champion_version"
            ]
        ),
        "from_parameters": (
            deepcopy(
                previous[
                    "parameters"
                ]
            )
        ),
        "to_parameters": (
            deepcopy(
                new[
                    "parameters"
                ]
            )
        ),
        "from_parameters_fingerprint": (
            previous[
                "parameters_fingerprint"
            ]
        ),
        "to_parameters_fingerprint": (
            new[
                "parameters_fingerprint"
            ]
        ),
        "manual_gate_version": (
            _require_nonempty_string(
                request.get(
                    "manual_gate_version"
                ),
                "manual_gate_version",
            )
        ),
        "manual_approval_received": True,
        "requires_manual_execution": True,
        "automatic_execution": False,
        "automatic_champion_promotion_allowed": False,
        "unattended_promotion_allowed": False,
        "real_money_execution_allowed": False,
        "automatic_rollback_allowed": False,
        "previous_record_hash": (
            previous_record_hash
        ),
    }

    record["record_hash"] = (
        _record_hash(record)
    )

    validate_promotion_audit_record(
        record,
        expected_previous_hash=(
            previous_record_hash
        ),
    )

    return record


def validate_promotion_audit_record(
    record: dict[str, Any],
    *,
    expected_previous_hash: (
        str | None
    ) = None,
) -> None:
    item = _require_mapping(
        record,
        "promotion audit record",
    )

    expected_fields = {
        "audit_version",
        "event_id",
        "recorded_at",
        "request_id",
        "request_version",
        "test_id",
        "proposal_id",
        "transaction_status",
        "from_champion_version",
        "to_champion_version",
        "from_parameters",
        "to_parameters",
        "from_parameters_fingerprint",
        "to_parameters_fingerprint",
        "manual_gate_version",
        "manual_approval_received",
        "requires_manual_execution",
        "automatic_execution",
        "automatic_champion_promotion_allowed",
        "unattended_promotion_allowed",
        "real_money_execution_allowed",
        "automatic_rollback_allowed",
        "previous_record_hash",
        "record_hash",
    }

    if set(item) != expected_fields:
        raise PromotionAuditError(
            "Promotion audit record schema mismatch."
        )

    if (
        item["audit_version"]
        != PROMOTION_AUDIT_VERSION
    ):
        raise PromotionAuditError(
            "Promotion audit version mismatch."
        )

    for field in (
        "event_id",
        "recorded_at",
        "request_id",
        "request_version",
        "test_id",
        "proposal_id",
        "from_champion_version",
        "to_champion_version",
        "from_parameters_fingerprint",
        "to_parameters_fingerprint",
        "manual_gate_version",
        "previous_record_hash",
        "record_hash",
    ):
        _require_nonempty_string(
            item.get(field),
            field,
        )

    if (
        item["transaction_status"]
        != PROMOTION_TX_COMPLETED
    ):
        raise PromotionAuditError(
            "Only completed promotions may "
            "enter audit history."
        )

    if (
        item[
            "from_champion_version"
        ]
        == item[
            "to_champion_version"
        ]
    ):
        raise PromotionAuditError(
            "Audit Champion versions must differ."
        )

    from_parameters = (
        _require_mapping(
            item[
                "from_parameters"
            ],
            "from_parameters",
        )
    )

    to_parameters = (
        _require_mapping(
            item[
                "to_parameters"
            ],
            "to_parameters",
        )
    )

    try:
        calculated_from_fingerprint = (
            build_parameter_fingerprint(
                from_parameters
            )
        )

        calculated_to_fingerprint = (
            build_parameter_fingerprint(
                to_parameters
            )
        )

    except ChampionConfigStoreError as exc:
        raise PromotionAuditError(
            "Promotion audit parameter "
            "snapshot is invalid."
        ) from exc

    if (
        calculated_from_fingerprint
        != item[
            "from_parameters_fingerprint"
        ]
    ):
        raise PromotionAuditError(
            "Audit source parameter "
            "fingerprint mismatch."
        )

    if (
        calculated_to_fingerprint
        != item[
            "to_parameters_fingerprint"
        ]
    ):
        raise PromotionAuditError(
            "Audit target parameter "
            "fingerprint mismatch."
        )

    if (
        item[
            "manual_approval_received"
        ]
        is not True
    ):
        raise PromotionAuditError(
            "Audit manual approval must be true."
        )

    if (
        item[
            "requires_manual_execution"
        ]
        is not True
    ):
        raise PromotionAuditError(
            "Audit manual execution requirement "
            "must be true."
        )

    for field in (
        "automatic_execution",
        "automatic_champion_promotion_allowed",
        "unattended_promotion_allowed",
        "real_money_execution_allowed",
        "automatic_rollback_allowed",
    ):
        if item[field] is not False:
            raise PromotionAuditError(
                "Unsafe audit permission enabled: "
                f"{field}"
            )

    try:
        timestamp = (
            datetime.fromisoformat(
                item[
                    "recorded_at"
                ]
            )
        )

    except ValueError as exc:
        raise PromotionAuditError(
            "Audit timestamp is invalid."
        ) from exc

    if timestamp.tzinfo is None:
        raise PromotionAuditError(
            "Audit timestamp must include timezone."
        )

    if (
        len(
            item[
                "previous_record_hash"
            ]
        )
        != 64
    ):
        raise PromotionAuditError(
            "Audit previous hash is invalid."
        )

    if (
        len(
            item[
                "record_hash"
            ]
        )
        != 64
    ):
        raise PromotionAuditError(
            "Audit record hash is invalid."
        )

    if (
        expected_previous_hash
        is not None
        and item[
            "previous_record_hash"
        ]
        != expected_previous_hash
    ):
        raise PromotionAuditError(
            "Promotion audit hash chain is broken."
        )

    if (
        item[
            "record_hash"
        ]
        != _record_hash(item)
    ):
        raise PromotionAuditError(
            "Promotion audit record "
            "integrity check failed."
        )


def _validate_history(
    history: Any,
) -> list[dict[str, Any]]:
    if not isinstance(
        history,
        list,
    ):
        raise PromotionAuditError(
            "Promotion audit history "
            "must be a list."
        )

    previous_hash = (
        PROMOTION_AUDIT_GENESIS_HASH
    )

    event_ids: set[str] = set()

    for record in history:
        validate_promotion_audit_record(
            record,
            expected_previous_hash=(
                previous_hash
            ),
        )

        event_id = (
            record[
                "event_id"
            ]
        )

        if event_id in event_ids:
            raise PromotionAuditError(
                "Duplicate promotion audit "
                "event detected."
            )

        event_ids.add(
            event_id
        )

        previous_hash = (
            record[
                "record_hash"
            ]
        )

    return history


def load_promotion_audit_history(
    path: Path = PROMOTION_AUDIT_PATH,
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
        raise PromotionAuditError(
            "Promotion audit history "
            "could not be loaded."
        ) from exc

    _validate_history(
        raw
    )

    return deepcopy(
        raw
    )


def _atomic_write_history(
    history: list[dict[str, Any]],
    path: Path,
) -> None:
    _validate_history(
        history
    )

    history_path = Path(path)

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
            prefix=(
                f".{history_path.name}."
            ),
            suffix=".tmp",
            delete=False,
        ) as temp_file:
            temp_path = Path(
                temp_file.name
            )

            json.dump(
                history,
                temp_file,
                indent=2,
                sort_keys=True,
                allow_nan=False,
            )

            temp_file.write(
                "\n"
            )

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
            raise PromotionAuditError(
                "Staged promotion audit "
                "history is invalid."
            ) from exc

        _validate_history(
            staged
        )

        if staged != history:
            raise PromotionAuditError(
                "Staged promotion audit "
                "history changed."
            )

        os.replace(
            temp_path,
            history_path,
        )

        temp_path = None

    except PromotionAuditError:
        raise

    except (
        OSError,
        TypeError,
        ValueError,
    ) as exc:
        raise PromotionAuditError(
            "Atomic promotion audit "
            "persistence failed."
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


def append_promotion_audit_record(
    *,
    previous_champion: dict[str, Any],
    new_champion: dict[str, Any],
    promotion_request: dict[str, Any],
    path: Path = PROMOTION_AUDIT_PATH,
    recorded_at: str | None = None,
) -> dict[str, Any]:
    history_path = Path(
        path
    )

    history = (
        load_promotion_audit_history(
            history_path
        )
    )

    previous_hash = (
        history[-1][
            "record_hash"
        ]
        if history
        else PROMOTION_AUDIT_GENESIS_HASH
    )

    record = (
        build_promotion_audit_record(
            previous_champion=(
                previous_champion
            ),
            new_champion=(
                new_champion
            ),
            promotion_request=(
                promotion_request
            ),
            previous_record_hash=(
                previous_hash
            ),
            recorded_at=recorded_at,
        )
    )

    if any(
        item["event_id"]
        == record["event_id"]
        for item in history
    ):
        raise PromotionAuditError(
            "Promotion audit event "
            "already exists."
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
        load_promotion_audit_history(
            history_path
        )
    )

    if persisted != updated:
        raise PromotionAuditError(
            "Persisted promotion audit "
            "verification failed."
        )

    return deepcopy(
        record
    )
