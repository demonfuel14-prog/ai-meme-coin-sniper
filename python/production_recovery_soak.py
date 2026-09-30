from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Mapping

from python.production_preflight import run_production_preflight

RECOVERY_SOAK_VERSION = "production_recovery_soak_v1"


def _hash(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run_read_only_recovery_soak(*, data_dir: Path, environ: Mapping[str, str], iterations: int = 25, enforce_railway_path: bool = True) -> dict[str, Any]:
    base = Path(data_dir)
    if iterations < 1 or iterations > 1000:
        raise ValueError("iterations must be between 1 and 1000")
    watched = [base / name for name in ("paper_trade_history.json", "production_paper_epoch.json", "production_paper_rollover_state.json")]
    before = {path.name: _hash(path) for path in watched}
    epoch = None
    for _ in range(iterations):
        report = run_production_preflight(data_dir=base, environ=environ, quarantine_on_error=False, enforce_railway_path=enforce_railway_path)
        if report.get("passed") is not True:
            raise RuntimeError("Recovery soak preflight failed")
        if epoch is None:
            epoch = report.get("epoch_id")
        elif report.get("epoch_id") != epoch:
            raise RuntimeError("Epoch changed during recovery soak")
    after = {path.name: _hash(path) for path in watched}
    if before != after:
        raise RuntimeError("Recovery soak mutated protected state")
    return {"version": RECOVERY_SOAK_VERSION, "passed": True, "iterations": iterations, "epoch_id": epoch, "state_unchanged": True}