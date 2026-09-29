"""Phase 5 Champion promotion idempotency protection.

A completed, audited promotion may be retried safely without writing
Champion state or appending another audit record.

This layer performs validation only. It never mutates Champion state,
audit history, experiment state, proposal state, or trading state.
"""

from __future__ import annotations
from python.champion_versioning import resolve_promotion_target_version

from copy import deepcopy
from pathlib import Path
from typing import Any

from python.champion_config_store import (
    ChampionConfigStoreError,
    build_champion_config,
    build_parameter_fingerprint,
    validate_champion_config,
)
from python.promotion_audit import (
    PROMOTION_AUDIT_PATH,
    PromotionAuditError,
    load_promotion_audit_history,
)
from python.promotion_request import (
    PROMOTION_REQUEST_STATUS_AUTHORIZED,
)


PROMOTION_IDEMPOTENCY_VERSION = (
    "promotion_idempotency_v1"
)

IDEMPOTENCY_STATUS_NEW = "NEW_PROMOTION"
IDEMPOTENCY_STATUS_REPLAY = "IDEMPOTENT_REPLAY"


class PromotionIdempotencyError(
    RuntimeError
):
    """Raised when a promotion retry cannot be proven safe."""


def _require_mapping(
    value: Any,
    field_name: str,
) -> dict[str, Any]:
    if not isinstance(
        value,
        dict,
    ):
        raise PromotionIdempotencyError(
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
        raise PromotionIdempotencyError(
            f"{field_name} must be a non-empty string."
        )

    return value


def _validate_request(
    request: dict[str, Any],
) -> None:
    if (
        request.get("status")
        != PROMOTION_REQUEST_STATUS_AUTHORIZED
    ):
        raise PromotionIdempotencyError(
            "Promotion request is not authorized."
        )

    for field in (
        "request_id",
        "request_version",
        "test_id",
        "proposal_id",
        "from_champion_version",
        "candidate_version",
        "from_parameters_fingerprint",
        "candidate_parameters_fingerprint",
        "manual_gate_version",
    ):
        _require_nonempty_string(
            request.get(field),
            field,
        )

    if (
        request.get(
            "manual_approval_received"
        )
        is not True
    ):
        raise PromotionIdempotencyError(
            "Manual approval is required."
        )

    if (
        request.get(
            "requires_manual_execution"
        )
        is not True
    ):
        raise PromotionIdempotencyError(
            "Manual execution is required."
        )

    false_fields = (
        "automatic_execution",
        "automatic_champion_promotion_allowed",
        "unattended_promotion_allowed",
        "real_money_execution_allowed",
        "automatic_rollback_allowed",
        "champion_mutation_performed",
        "transaction_executed",
        "rollback_executed",
    )

    for field in false_fields:
        if request.get(field) is not False:
            raise PromotionIdempotencyError(
                "Unsafe promotion request field "
                f"enabled: {field}"
            )

    from_parameters = _require_mapping(
        request.get(
            "from_parameters"
        ),
        "from_parameters",
    )

    candidate_parameters = _require_mapping(
        request.get(
            "candidate_parameters"
        ),
        "candidate_parameters",
    )

    try:
        from_fingerprint = (
            build_parameter_fingerprint(
                from_parameters
            )
        )

        candidate_fingerprint = (
            build_parameter_fingerprint(
                candidate_parameters
            )
        )

    except ChampionConfigStoreError as exc:
        raise PromotionIdempotencyError(
            "Promotion request contains invalid "
            "parameter snapshots."
        ) from exc

    if (
        from_fingerprint
        != request[
            "from_parameters_fingerprint"
        ]
    ):
        raise PromotionIdempotencyError(
            "Promotion request source "
            "fingerprint mismatch."
        )

    if (
        candidate_fingerprint
        != request[
            "candidate_parameters_fingerprint"
        ]
    ):
        raise PromotionIdempotencyError(
            "Promotion request candidate "
            "fingerprint mismatch."
        )


def _validate_replay_record(
    *,
    record: dict[str, Any],
    request: dict[str, Any],
    current_champion: dict[str, Any],
) -> dict[str, Any]:
    exact_fields = (
        (
            "request_id",
            "request_id",
        ),
        (
            "request_version",
            "request_version",
        ),
        (
            "test_id",
            "test_id",
        ),
        (
            "proposal_id",
            "proposal_id",
        ),
        (
            "from_champion_version",
            "from_champion_version",
        ),
        (
            "to_champion_version",
            "target_champion_version",
        ),
        (
            "from_parameters_fingerprint",
            "from_parameters_fingerprint",
        ),
        (
            "to_parameters_fingerprint",
            "candidate_parameters_fingerprint",
        ),
        (
            "manual_gate_version",
            "manual_gate_version",
        ),
    )

    for audit_field, request_field in exact_fields:
        if (
            record.get(audit_field)
            != request.get(request_field)
        ):
            raise PromotionIdempotencyError(
                "Existing promotion audit record "
                "does not match retry request: "
                f"{request_field}"
            )

    if (
        record.get("from_parameters")
        != request.get("from_parameters")
    ):
        raise PromotionIdempotencyError(
            "Existing audit source parameters "
            "do not match retry request."
        )

    if (
        record.get("to_parameters")
        != request.get("candidate_parameters")
    ):
        raise PromotionIdempotencyError(
            "Existing audit candidate parameters "
            "do not match retry request."
        )

    if (
        record.get(
            "manual_approval_received"
        )
        is not True
    ):
        raise PromotionIdempotencyError(
            "Existing audit record lacks "
            "manual approval."
        )

    if (
        record.get(
            "requires_manual_execution"
        )
        is not True
    ):
        raise PromotionIdempotencyError(
            "Existing audit record lacks "
            "manual execution protection."
        )

    for field in (
        "automatic_execution",
        "automatic_champion_promotion_allowed",
        "unattended_promotion_allowed",
        "real_money_execution_allowed",
        "automatic_rollback_allowed",
    ):
        if record.get(field) is not False:
            raise PromotionIdempotencyError(
                "Existing audit record contains "
                f"unsafe permission: {field}"
            )

    if (
        current_champion.get(
            "champion_version"
        )
        != record.get(
            "to_champion_version"
        )
    ):
        raise PromotionIdempotencyError(
            "Promotion is audited as completed "
            "but canonical Champion version "
            "does not match the audited target."
        )

    if (
        current_champion.get(
            "parameters"
        )
        != record.get(
            "to_parameters"
        )
    ):
        raise PromotionIdempotencyError(
            "Promotion is audited as completed "
            "but canonical Champion parameters "
            "do not match the audited target."
        )

    if (
        current_champion.get(
            "parameters_fingerprint"
        )
        != record.get(
            "to_parameters_fingerprint"
        )
    ):
        raise PromotionIdempotencyError(
            "Promotion is audited as completed "
            "but canonical Champion fingerprint "
            "does not match the audited target."
        )

    previous_champion = (
        build_champion_config(
            record[
                "from_champion_version"
            ],
            record[
                "from_parameters"
            ],
        )
    )

    return previous_champion


def evaluate_promotion_idempotency(
    *,
    current_champion: dict[str, Any],
    promotion_request: dict[str, Any],
    audit_path: Path = PROMOTION_AUDIT_PATH,
) -> dict[str, Any]:
    """Detect an exact safe replay before stale-baseline validation."""

    champion = _require_mapping(
        current_champion,
        "current_champion",
    )

    request = _require_mapping(
        promotion_request,
        "promotion_request",
    )
    request = dict(request)

    resolved_target_champion_version = (
        resolve_promotion_target_version(
            request
        )
    )

    if resolved_target_champion_version is None:
        raise PromotionIdempotencyError(
            "Promotion target Champion version is invalid."
        )

    request["target_champion_version"] = (
        resolved_target_champion_version
    )

    try:
        validate_champion_config(
            champion
        )

    except ChampionConfigStoreError as exc:
        raise PromotionIdempotencyError(
            "Canonical Champion is invalid."
        ) from exc

    _validate_request(
        request
    )

    try:
        history = (
            load_promotion_audit_history(
                audit_path
            )
        )

    except PromotionAuditError as exc:
        raise PromotionIdempotencyError(
            "Promotion audit history failed "
            "integrity validation."
        ) from exc

    request_id = request[
        "request_id"
    ]

    matching_records = [
        record
        for record in history
        if record.get(
            "request_id"
        ) == request_id
    ]

    if not matching_records:
        return {
            "idempotency_version": (
                PROMOTION_IDEMPOTENCY_VERSION
            ),
            "status": (
                IDEMPOTENCY_STATUS_NEW
            ),
            "request_id": request_id,
            "idempotent_replay": False,
            "existing_audit_record": False,
            "audit_record": None,
            "previous_champion": None,
            "promotion_may_continue": True,
            "champion_mutation_performed": False,
            "transaction_executed": False,
            "audit_record_appended": False,
            "rollback_executed": False,
            "automatic_champion_promotion_allowed": False,
            "unattended_promotion_allowed": False,
            "real_money_execution_allowed": False,
            "automatic_rollback_allowed": False,
        }

    if len(matching_records) != 1:
        raise PromotionIdempotencyError(
            "Multiple audit records exist for "
            "the same promotion request."
        )

    record = matching_records[0]

    previous_champion = (
        _validate_replay_record(
            record=record,
            request=request,
            current_champion=champion,
        )
    )

    return {
        "idempotency_version": (
            PROMOTION_IDEMPOTENCY_VERSION
        ),
        "status": (
            IDEMPOTENCY_STATUS_REPLAY
        ),
        "request_id": request_id,
        "idempotent_replay": True,
        "existing_audit_record": True,
        "audit_record": deepcopy(
            record
        ),
        "previous_champion": deepcopy(
            previous_champion
        ),
        "promotion_may_continue": False,
        "champion_mutation_performed": False,
        "transaction_executed": False,
        "audit_record_appended": False,
        "rollback_executed": False,
        "automatic_champion_promotion_allowed": False,
        "unattended_promotion_allowed": False,
        "real_money_execution_allowed": False,
        "automatic_rollback_allowed": False,
    }
