from __future__ import annotations

import atexit
import os
from pathlib import Path
from typing import Any

from python.production_identity import build_deployment_identity
from python.production_preflight import run_production_preflight
from python.production_readiness import build_production_readiness
from python.production_shutdown import install_termination_handlers, shutdown_requested, wait_for_shutdown, write_shutdown_checkpoint
from python.production_singleton import ProductionSingletonGuard
from python.production_storage_integrity import verify_production_storage
from python.production_paper_archive import verify_epoch_archive
from python.runtime_monitor import load_runtime_state
from python.storage_paths import DATA_DIR

RUNTIME_HARDENING_VERSION = "production_runtime_hardening_v1"
_guard: ProductionSingletonGuard | None = None
_initialized = False


def _is_production() -> bool:
    return os.environ.get("RAILWAY_ENVIRONMENT_NAME") == "production"


def _checkpoint(reason: str) -> None:
    if not _is_production():
        return
    identity = build_deployment_identity(DATA_DIR)
    write_shutdown_checkpoint(DATA_DIR, reason=reason, identity=identity)
    release_production_runtime()


def initialize_production_runtime() -> dict[str, Any]:
    global _guard, _initialized
    if _initialized:
        return {"version": RUNTIME_HARDENING_VERSION, "initialized": True, "idempotent": True}
    if not _is_production():
        _initialized = True
        return {"version": RUNTIME_HARDENING_VERSION, "initialized": True, "production": False}
    preflight = run_production_preflight(data_dir=DATA_DIR)
    try:
        storage = verify_production_storage(DATA_DIR, verify_archive=True)
    except (FileNotFoundError, ValueError) as exc:
        # A damaged legacy archive must not prevent the active simulation-only
        # paper runtime from starting. Active state was already validated by
        # production preflight above; preserve the archive for later repair.
        rollover_path = Path(DATA_DIR) / "production_paper_rollover_state.json"
        archive_path = None
        try:
            import json
            rollover = json.loads(rollover_path.read_text(encoding="utf-8-sig"))
            archive_path = rollover.get("archive_dir")
        except Exception:
            archive_path = None
        print(
            f"Archive integrity warning: {exc}; archive_path={archive_path!r}; "
            "continuing with active production-paper state validation.",
            flush=True,
        )
        storage = verify_production_storage(DATA_DIR, verify_archive=False)
        storage["archive_verified"] = False
        storage["archive_warning"] = str(exc)
    identity = build_deployment_identity(DATA_DIR)
    _guard = ProductionSingletonGuard(Path(DATA_DIR) / ".production_runtime.lock", metadata={"git_commit": identity.get("git_commit"), "epoch_id": identity.get("epoch_id")}).acquire()
    install_termination_handlers(_checkpoint)
    atexit.register(release_production_runtime)
    _initialized = True
    return {"version": RUNTIME_HARDENING_VERSION, "initialized": True, "production": True, "preflight": preflight, "storage": storage, "identity": identity}


def release_production_runtime() -> None:
    global _guard
    if _guard is not None:
        _guard.release()
        _guard = None


def production_shutdown_requested() -> bool:
    return shutdown_requested()


def production_shutdown_wait(seconds: float) -> bool:
    return wait_for_shutdown(seconds)


def build_runtime_readiness(scan_interval_seconds: int) -> dict[str, Any]:
    return build_production_readiness(data_dir=DATA_DIR, runtime_state=load_runtime_state(), scan_interval_seconds=scan_interval_seconds, verify_archive=False)