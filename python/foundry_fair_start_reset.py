from __future__ import annotations

import hashlib
import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path

from python.storage_paths import data_path

RESET_FILES = (
    "phase23_strategy_archive.json",
    "phase23_evolution_state.json",
    "phase23_evolution_leaderboard.json",
    "phase21_research_state.json",
    "phase21_candidate_leaderboard.json",
    "foundry_orchestrator_state.json",
    "foundry_strategy_store.json",
    "foundry_live_research_state.json",
    "foundry_research_pipeline_checkpoint.json",
)

PROTECTED_FILES = (
    "paper_trade_history.json",
    "champion_config.json",
    "runtime_state.json",
    "phase22_market_observations.json",
    "phase22_counterfactual_state.json",
    "scanner_state.json",
)

RESET_MARKER = data_path("foundry_fair_start_reset.json")


def _digest(path: Path) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def maybe_run_foundry_fair_start_reset() -> dict:
    token = os.getenv("FOUNDRY_FAIR_START_RESET_TOKEN", "").strip()
    if not token:
        return {"status": "disabled"}

    token_fingerprint = hashlib.sha256(token.encode("utf-8")).hexdigest()
    if RESET_MARKER.exists():
        try:
            marker = json.loads(RESET_MARKER.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            marker = {}
        legacy_match = marker.get("token") == token
        fingerprint_match = marker.get("token_fingerprint") == token_fingerprint
        if marker.get("status") == "complete" and (legacy_match or fingerprint_match):
            if legacy_match:
                marker.pop("token", None)
                marker["token_fingerprint"] = token_fingerprint
                RESET_MARKER.write_text(
                    json.dumps(marker, indent=2, sort_keys=True),
                    encoding="utf-8",
                )
            return {"status": "already_complete", "token_fingerprint": token_fingerprint}

    before = {name: _digest(data_path(name)) for name in PROTECTED_FILES}
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_dir = data_path("backups") / f"strategy_hq_reset_{timestamp}"
    backup_dir.mkdir(parents=True, exist_ok=False)

    reset = []
    for name in RESET_FILES:
        source = data_path(name)
        if source.exists():
            shutil.copy2(source, backup_dir / name)
            source.unlink()
            reset.append(name)

    after = {name: _digest(data_path(name)) for name in PROTECTED_FILES}
    if before != after:
        raise RuntimeError("protected production state changed during Foundry reset")

    marker = {
        "status": "complete",
        "token_fingerprint": token_fingerprint,
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "backup_dir": str(backup_dir),
        "reset_files": reset,
        "protected_hashes": after,
    }
    RESET_MARKER.write_text(json.dumps(marker, indent=2, sort_keys=True), encoding="utf-8")
    return marker
