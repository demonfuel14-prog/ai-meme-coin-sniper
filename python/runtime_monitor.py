from __future__ import annotations
import os
from python.storage_paths import data_path
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


RUNTIME_STATE_PATH = data_path(
    "runtime_state.json"
)


def _now() -> str:
    return datetime.now(
        timezone.utc
    ).isoformat()


def load_runtime_state() -> dict[str, Any]:
    if not RUNTIME_STATE_PATH.exists():
        return {}

    try:
        with RUNTIME_STATE_PATH.open(
            "r",
            encoding="utf-8",
        ) as file:
            data = json.load(file)

        if isinstance(data, dict):
            return data

    except (
        OSError,
        json.JSONDecodeError,
    ):
        pass

    return {}


def save_runtime_state(
    state: dict[str, Any],
) -> None:
    RUNTIME_STATE_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_path = (
        RUNTIME_STATE_PATH.with_suffix(
            ".tmp"
        )
    )

    with temporary_path.open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            state,
            file,
            indent=2,
        )

    temporary_path.replace(
        RUNTIME_STATE_PATH
    )


def mark_bot_started() -> None:
    state = load_runtime_state()

    state["bot_started_at"] = _now()
    state["bot_status"] = "RUNNING"
    state["consecutive_scan_failures"] = 0

    save_runtime_state(state)


def mark_scan_started() -> None:
    state = load_runtime_state()

    state["last_scan_started_at"] = _now()
    state["scanner_status"] = "SCANNING"

    save_runtime_state(state)


def mark_scan_success() -> None:
    state = load_runtime_state()

    state["last_scan_success_at"] = _now()
    state["scanner_status"] = "HEALTHY"
    state["last_scan_error"] = None
    state["consecutive_scan_failures"] = 0

    state["successful_scans"] = (
        int(
            state.get(
                "successful_scans",
                0,
            )
        )
        + 1
    )

    save_runtime_state(state)


def mark_scan_failure(
    error: str,
) -> None:
    state = load_runtime_state()

    state["last_scan_failure_at"] = _now()
    state["scanner_status"] = "ERROR"
    state["last_scan_error"] = str(error)

    state["consecutive_scan_failures"] = (
        int(
            state.get(
                "consecutive_scan_failures",
                0,
            )
        )
        + 1
    )

    state["failed_scans"] = (
        int(
            state.get(
                "failed_scans",
                0,
            )
        )
        + 1
    )

    save_runtime_state(state)

def startup_alert_identity() -> str:
    """Return a stable identity for one deployed Railway release."""
    return (
        os.environ.get("RAILWAY_DEPLOYMENT_ID", "").strip()
        or os.environ.get("RAILWAY_GIT_COMMIT_SHA", "").strip()
        or os.environ.get("RAILWAY_SERVICE_ID", "").strip()
        or "local-runtime"
    )


def claim_startup_alert(identity: str | None = None) -> bool:
    """Atomically claim the startup alert for this deployment identity."""
    deployment_identity = (identity or startup_alert_identity()).strip()
    state = load_runtime_state()

    if state.get("startup_alert_identity") == deployment_identity:
        return False

    state["startup_alert_identity"] = deployment_identity
    state["startup_alert_claimed_at"] = _now()
    save_runtime_state(state)
    return True


def release_startup_alert_claim(identity: str | None = None) -> None:
    """Release a failed claim so a later process can retry the notification."""
    deployment_identity = (identity or startup_alert_identity()).strip()
    state = load_runtime_state()
    if state.get("startup_alert_identity") != deployment_identity:
        return
    state.pop("startup_alert_identity", None)
    state.pop("startup_alert_claimed_at", None)
    save_runtime_state(state)
