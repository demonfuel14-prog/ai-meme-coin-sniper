from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

from python.champion_config_store import (
    CHAMPION_CONFIG_PATH,
    load_champion_config,
)
from python.champion_promotion_contract import (
    AUTOMATIC_CHAMPION_PROMOTION_ALLOWED,
    AUTOMATIC_ROLLBACK_ALLOWED,
    REAL_MONEY_EXECUTION_ALLOWED,
    ROLLBACK_REQUIRES_MANUAL_APPROVAL,
    UNATTENDED_PROMOTION_ALLOWED,
)
from python.promotion_audit import (
    PROMOTION_AUDIT_PATH,
    load_promotion_audit_history,
)
from python.promotion_recovery import (
    PROMOTION_RECOVERY_PATH,
    load_promotion_recovery_state,
)
from python.rollback_audit import (
    ROLLBACK_AUDIT_PATH,
    load_rollback_audit_history,
)
from python.rollback_snapshot import (
    ROLLBACK_SNAPSHOT_HISTORY_PATH,
    load_rollback_snapshot_history,
)


class ChampionDashboardStatusError(RuntimeError):
    """Raised when dashboard safety state is invalid."""


def get_dashboard_safety_status() -> dict[str, bool]:
    """Return immutable safety facts for read-only dashboard display."""
    return {
        "automatic_champion_promotion_allowed": bool(
            AUTOMATIC_CHAMPION_PROMOTION_ALLOWED
        ),
        "unattended_promotion_allowed": bool(
            UNATTENDED_PROMOTION_ALLOWED
        ),
        "real_money_execution_allowed": bool(
            REAL_MONEY_EXECUTION_ALLOWED
        ),
        "automatic_rollback_allowed": bool(
            AUTOMATIC_ROLLBACK_ALLOWED
        ),
        "rollback_requires_manual_approval": bool(
            ROLLBACK_REQUIRES_MANUAL_APPROVAL
        ),
    }


def _assert_safe_contract(
    safety: dict[str, bool],
) -> None:
    unsafe_fields = (
        "automatic_champion_promotion_allowed",
        "unattended_promotion_allowed",
        "real_money_execution_allowed",
        "automatic_rollback_allowed",
    )

    for field in unsafe_fields:
        if safety[field] is not False:
            raise ChampionDashboardStatusError(
                f"Unsafe dashboard contract enabled: {field}"
            )

    if (
        safety["rollback_requires_manual_approval"]
        is not True
    ):
        raise ChampionDashboardStatusError(
            "Manual rollback approval requirement is disabled."
        )


def _champion_summary(
    champion: dict[str, Any] | None,
) -> dict[str, Any]:
    if champion is None:
        return {
            "configured": False,
            "champion_version": None,
            "parameters": None,
            "parameters_fingerprint": None,
        }

    return {
        "configured": True,
        "champion_version": champion["champion_version"],
        "parameters": deepcopy(champion["parameters"]),
        "parameters_fingerprint": (
            champion["parameters_fingerprint"]
        ),
    }


def _promotion_summary(
    record: dict[str, Any] | None,
) -> dict[str, Any] | None:
    if record is None:
        return None

    return {
        "event_id": record.get("event_id"),
        "recorded_at": record.get("recorded_at"),
        "request_id": record.get("request_id"),
        "test_id": record.get("test_id"),
        "proposal_id": record.get("proposal_id"),
        "transaction_status": record.get(
            "transaction_status"
        ),
        "from_champion_version": record.get(
            "from_champion_version"
        ),
        "to_champion_version": record.get(
            "to_champion_version"
        ),
        "manual_approval_received": record.get(
            "manual_approval_received"
        ),
        "automatic_execution": record.get(
            "automatic_execution"
        ),
    }


def _promotion_recovery_summary(
    record: dict[str, Any] | None,
) -> dict[str, Any] | None:
    if record is None:
        return None

    source = record.get("source_champion")
    target = record.get("target_champion")

    source_version = None
    target_version = None

    if isinstance(source, dict):
        source_version = source.get(
            "champion_version"
        )

    if isinstance(target, dict):
        target_version = target.get(
            "champion_version"
        )

    return {
        "status": record.get("status"),
        "request_id": record.get("request_id"),
        "test_id": record.get("test_id"),
        "proposal_id": record.get("proposal_id"),
        "source_champion_version": source_version,
        "target_champion_version": target_version,
    }


def _snapshot_summary(
    record: dict[str, Any] | None,
) -> dict[str, Any] | None:
    if record is None:
        return None

    source = record.get("source_champion")
    target = record.get("target_champion")

    source_version = None
    target_version = None

    if isinstance(source, dict):
        source_version = source.get(
            "champion_version"
        )

    if isinstance(target, dict):
        target_version = target.get(
            "champion_version"
        )

    return {
        "snapshot_id": record.get("snapshot_id"),
        "request_id": record.get("request_id"),
        "test_id": record.get("test_id"),
        "proposal_id": record.get("proposal_id"),
        "created_at": record.get("created_at"),
        "source_champion_version": source_version,
        "target_champion_version": target_version,
        "automatic_rollback_allowed": record.get(
            "automatic_rollback_allowed"
        ),
        "rollback_executed": record.get(
            "rollback_executed"
        ),
    }


def _rollback_summary(
    record: dict[str, Any] | None,
) -> dict[str, Any] | None:
    if record is None:
        return None

    return {
        "event_id": record.get("event_id"),
        "recorded_at": record.get("recorded_at"),
        "rollback_request_id": record.get(
            "rollback_request_id"
        ),
        "promotion_request_id": record.get(
            "promotion_request_id"
        ),
        "from_champion_version": record.get(
            "from_champion_version"
        ),
        "to_champion_version": record.get(
            "to_champion_version"
        ),
        "manual_approval_received": record.get(
            "manual_approval_received"
        ),
        "automatic_execution": record.get(
            "automatic_execution"
        ),
        "rollback_executed": record.get(
            "rollback_executed"
        ),
    }


def build_champion_dashboard_status(
    *,
    champion_config_path: Path = CHAMPION_CONFIG_PATH,
    promotion_audit_path: Path = PROMOTION_AUDIT_PATH,
    promotion_recovery_path: Path = PROMOTION_RECOVERY_PATH,
    rollback_snapshot_path: Path = (
        ROLLBACK_SNAPSHOT_HISTORY_PATH
    ),
    rollback_audit_path: Path = ROLLBACK_AUDIT_PATH,
) -> dict[str, Any]:
    """
    Build a validated, read-only Phase 5 dashboard snapshot.

    Missing persistence files are a valid empty state.
    Existing corrupt/tampered persistence fails closed through
    the underlying validated loaders.
    """

    safety = get_dashboard_safety_status()
    _assert_safe_contract(safety)

    champion = load_champion_config(
        Path(champion_config_path)
    )

    promotion_history = (
        load_promotion_audit_history(
            Path(promotion_audit_path)
        )
    )

    promotion_recovery = (
        load_promotion_recovery_state(
            Path(promotion_recovery_path)
        )
    )

    rollback_snapshots = (
        load_rollback_snapshot_history(
            Path(rollback_snapshot_path)
        )
    )

    rollback_history = (
        load_rollback_audit_history(
            Path(rollback_audit_path)
        )
    )

    latest_promotion = (
        promotion_history[-1]
        if promotion_history
        else None
    )

    latest_snapshot = (
        rollback_snapshots[-1]
        if rollback_snapshots
        else None
    )

    latest_rollback = (
        rollback_history[-1]
        if rollback_history
        else None
    )

    return {
        "available": True,
        "read_only": True,
        "champion": _champion_summary(
            champion
        ),
        "promotion": {
            "history_count": len(
                promotion_history
            ),
            "latest": _promotion_summary(
                latest_promotion
            ),
            "recovery": (
                _promotion_recovery_summary(
                    promotion_recovery
                )
            ),
        },
        "rollback": {
            "snapshot_available": bool(
                rollback_snapshots
            ),
            "snapshot_count": len(
                rollback_snapshots
            ),
            "latest_snapshot": (
                _snapshot_summary(
                    latest_snapshot
                )
            ),
            "history_count": len(
                rollback_history
            ),
            "latest": _rollback_summary(
                latest_rollback
            ),
        },
        "safety": safety,
    }
