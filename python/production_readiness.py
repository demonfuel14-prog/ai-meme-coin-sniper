from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Mapping

from python.production_freshness import evaluate_scanner_freshness
from python.production_health import build_production_health
from python.production_identity import build_deployment_identity
from python.production_preflight import run_production_preflight
from python.production_storage_integrity import verify_production_storage
from python.production_telemetry import collect_runtime_telemetry

READINESS_VERSION = "production_readiness_v1"


def build_production_readiness(*, data_dir: Path, runtime_state: dict[str, Any], scan_interval_seconds: int, environ: Mapping[str, str] | None = None, verify_archive: bool = False) -> dict[str, Any]:
    env = dict(os.environ if environ is None else environ)
    preflight = run_production_preflight(data_dir=data_dir, environ=env, quarantine_on_error=False)
    freshness = evaluate_scanner_freshness(runtime_state, scan_interval_seconds=scan_interval_seconds)
    storage = verify_production_storage(data_dir, verify_archive=verify_archive)
    identity = build_deployment_identity(data_dir, environ=env)
    telemetry = collect_runtime_telemetry(data_dir)
    health = build_production_health(runtime_state=runtime_state, preflight=preflight, freshness=freshness, storage=storage, identity=identity)
    return {
        "version": READINESS_VERSION,
        "ready": health["ready"],
        "status": health["status"],
        "health": health,
        "preflight": preflight,
        "freshness": freshness,
        "storage": storage,
        "identity": identity,
        "telemetry": telemetry,
        "simulation_only": True,
        "automatic_champion_promotion_allowed": False,
        "real_money_execution_allowed": False,
    }