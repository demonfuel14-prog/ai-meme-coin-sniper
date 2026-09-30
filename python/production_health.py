from __future__ import annotations

from typing import Any

HEALTH_VERSION = "production_health_v1"


def build_production_health(*, runtime_state: dict[str, Any], preflight: dict[str, Any], freshness: dict[str, Any] | None = None, storage: dict[str, Any] | None = None, identity: dict[str, Any] | None = None) -> dict[str, Any]:
    failures = int(runtime_state.get("consecutive_scan_failures", 0) or 0)
    preflight_ok = preflight.get("passed") is True
    storage_ok = storage is None or storage.get("healthy") is True
    freshness_status = None if freshness is None else freshness.get("status")
    freshness_ok = freshness_status in (None, "FRESH", "STARTING")
    safety_ok = preflight.get("simulation_only") is True and preflight.get("automatic_champion_promotion_allowed", False) is False
    ready = preflight_ok and storage_ok and freshness_ok and safety_ok and failures < 3
    return {
        "version": HEALTH_VERSION,
        "status": "healthy" if ready else "degraded",
        "ready": ready,
        "simulation_only": True,
        "automatic_champion_promotion_allowed": False,
        "consecutive_scan_failures": failures,
        "scanner_status": runtime_state.get("scanner_status", "UNKNOWN"),
        "last_scan_success_at": runtime_state.get("last_scan_success_at"),
        "last_scan_error": runtime_state.get("last_scan_error"),
        "freshness": freshness,
        "storage": storage,
        "identity": identity,
    }