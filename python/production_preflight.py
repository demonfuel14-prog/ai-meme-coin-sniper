from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Mapping

from python.production_state_quarantine import (
    ProductionStateQuarantineError,
    find_stale_artifacts,
    quarantine_snapshot,
    validate_or_quarantine_json,
)

PREFLIGHT_VERSION = "production_preflight_v1"

class ProductionPreflightError(RuntimeError):
    pass


def _fail(message: str) -> None:
    raise ProductionPreflightError(message)


def run_production_preflight(*, data_dir: Path, environ: Mapping[str, str] | None = None, quarantine_on_error: bool = True, enforce_railway_path: bool = True) -> dict[str, Any]:
    env = dict(os.environ if environ is None else environ)
    base = Path(data_dir)
    is_railway = env.get("RAILWAY_ENVIRONMENT_NAME") == "production"
    if not is_railway:
        return {"version": PREFLIGHT_VERSION, "status": "SKIPPED_NON_PRODUCTION", "passed": True, "simulation_only": True}
    if enforce_railway_path and env.get("RAILWAY_VOLUME_MOUNT_PATH") != "/data":
        _fail("Railway production volume must be mounted at /data")
    if enforce_railway_path and base.resolve() != Path("/data").resolve():
        _fail("Production DATA_DIR must resolve to /data")
    required = {
        "paper": (base / "paper_trade_history.json", dict),
        "lineage": (base / "production_paper_epoch.json", dict),
        "rollover": (base / "production_paper_rollover_state.json", dict),
    }
    loaded: dict[str, Any] = {}
    for key, (path, expected) in required.items():
        if not path.is_file():
            _fail(f"Missing required production state: {path.name}")
        try:
            loaded[key] = validate_or_quarantine_json(path, expected_type=expected, quarantine_root=base / "backups" / "production_state_quarantine")
        except ProductionStateQuarantineError as exc:
            _fail(str(exc))
    optional_json = {
        "runtime_state.json": dict,
        "scanner_state.json": dict,
        "daily_limit_state.json": dict,
        "daily_limit_config.json": dict,
        "challenger_test_state.json": dict,
        "strategy_proposal_history.json": list,
        "experiment_history.json": list,
        "champion_challenger_history.json": list,
        "champion_challenger_shadow_history.json": list,
    }
    for name, expected in optional_json.items():
        path = base / name
        if not path.is_file():
            continue
        try:
            validate_or_quarantine_json(path, expected_type=expected, quarantine_root=base / "backups" / "production_state_quarantine")
        except ProductionStateQuarantineError as exc:
            _fail(str(exc))
    paper = loaded["paper"]
    lineage = loaded["lineage"]
    rollover = loaded["rollover"]
    if rollover.get("status") != "COMPLETED":
        _fail("Production paper rollover is not completed")
    if lineage.get("epoch_id") != rollover.get("new_epoch_id"):
        _fail("Production epoch lineage does not match rollover state")
    if lineage.get("mode") != "simulation_only":
        _fail("Production epoch is not simulation-only")
    if lineage.get("automatic_champion_promotion_allowed") is not False:
        _fail("Automatic Champion promotion must remain disabled")
    if float(lineage.get("starting_balance_usd", -1)) != 1000.0:
        _fail("Epoch lineage starting balance is not $1000")
    if float(paper.get("starting_balance", -1)) != 1000.0:
        _fail("Active paper account starting balance is not $1000")
    stale = find_stale_artifacts(base)
    if stale:
        if not quarantine_on_error:
            _fail("Stale production temp artifacts detected")
        recovered: list[str] = []
        for path in stale:
            quarantine_snapshot(path, reason="stale production temp artifact", quarantine_root=base / "backups" / "production_state_quarantine")
            # quarantine_snapshot verifies a byte-for-byte copy before returning.
            # A stale atomic-write scratch file is not authoritative state; once
            # preserved in quarantine, remove it from the active production root
            # so the same artifact cannot permanently brick every restart.
            path.unlink()
            recovered.append(path.name)
        remaining = find_stale_artifacts(base)
        if remaining:
            _fail("Stale production temp artifacts remain after quarantine")
    return {
        "version": PREFLIGHT_VERSION,
        "status": "PASSED",
        "passed": True,
        "simulation_only": True,
        "epoch_id": lineage["epoch_id"],
        "validation_run_id": lineage.get("validation_run_id"),
        "automatic_champion_promotion_allowed": False,
        "recovered_stale_artifacts": recovered if "recovered" in locals() else [],
    }