from __future__ import annotations

import json
import os
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from python.foundry_research_swarm import (
    MAX_ACTIVE_POPULATION,
    build_research_swarm,
    validate_research_swarm,
)
from python.foundry_strategy_genome import canonical_genome_payload
from python.foundry_strategy_hq import build_strategy_hq_snapshot
from python.foundry_strategy_store import load_store, upsert_strategy

VERSION = "phase24_foundry_runtime_orchestrator_v1"
DEFAULT_INTERVAL_SECONDS = 300
DEFAULT_ACTIVE_POPULATION = 240
AUTOMATIC_PRODUCTION_PROMOTION = False
PRODUCTION_RUNTIME_CONNECTED = False
REAL_MONEY_EXECUTION_AUTHORITY = False
WALLET_AUTHORITY = False

_lock = threading.Lock()
_worker: threading.Thread | None = None
_stop = threading.Event()


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _data_path(name: str) -> Path:
    try:
        from python.storage_paths import data_path
        return Path(data_path(name))
    except Exception:
        root = Path(os.environ.get("FOUNDRY_DATA_DIR", "data"))
        return root / name


def _atomic_write(path: Path, payload: dict[str, Any]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
    os.close(fd)
    try:
        Path(temp_name).write_text(
            json.dumps(payload, indent=2, sort_keys=True, default=str),
            encoding="utf-8",
        )
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def _read_state(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def run_foundry_cycle(
    *,
    store_path: Path | None = None,
    state_path: Path | None = None,
    target_active_population: int | None = None,
) -> dict[str, Any]:
    store_path = Path(store_path or _data_path("foundry_strategy_store.json"))
    state_path = Path(state_path or _data_path("foundry_orchestrator_state.json"))
    target = int(
        target_active_population
        or os.environ.get("FOUNDRY_ACTIVE_POPULATION", DEFAULT_ACTIVE_POPULATION)
    )
    if target < 1 or target > MAX_ACTIVE_POPULATION:
        raise ValueError(f"FOUNDRY_ACTIVE_POPULATION must be 1..{MAX_ACTIVE_POPULATION}")

    previous = _read_state(state_path)
    generation = int(previous.get("generation", 0))
    plan = build_research_swarm(
        generation=generation,
        target_active_population=target,
    )
    errors = validate_research_swarm(plan)
    if errors:
        raise ValueError("invalid Foundry swarm: " + ", ".join(errors))

    existing = load_store(store_path).get("strategies", {})
    inserted = 0
    for candidate in plan.candidates:
        if candidate.candidate_id in existing:
            continue
        upsert_strategy(
            store_path,
            candidate.candidate_id,
            genome=canonical_genome_payload(candidate.genome, include_strategy_id=True),
            evidence_fingerprint=(
                f"seed_only_generation_{generation}_no_market_outcome_evidence"
            ),
            status="PROMISING",
            qualification={
                "score": 0.0,
                "qualified": False,
                "reason": "awaiting_independent_opportunity_evidence",
            },
        )
        inserted += 1

    hq = build_strategy_hq_snapshot(store_path)
    cycle_count = int(previous.get("cycle_count", 0)) + 1
    state = {
        "version": VERSION,
        "status": "READY",
        "ready": True,
        "research_only": True,
        "orchestration_active": True,
        "generation": generation,
        "cycle_count": cycle_count,
        "last_cycle_at": _utc_now(),
        "last_error": None,
        "target_active_population": target,
        "candidate_population": len(plan.candidates),
        "new_candidates_seeded": inserted,
        "strategy_store_count": int(hq.get("strategy_count", 0)),
        "lifecycle_counts": hq.get("lifecycle_counts", {}),
        "automatic_production_promotion": AUTOMATIC_PRODUCTION_PROMOTION,
        "production_runtime_connected": PRODUCTION_RUNTIME_CONNECTED,
        "real_money_execution_authority": REAL_MONEY_EXECUTION_AUTHORITY,
        "wallet_authority": WALLET_AUTHORITY,
        "manual_foundry_champion_activation_available": True,
        "qualification_requires_independent_evidence": True,
        "seed_candidates_are_not_qualified": True,
    }
    _atomic_write(state_path, state)
    return state


def status(state_path: Path | None = None) -> dict[str, Any]:
    path = Path(state_path or _data_path("foundry_orchestrator_state.json"))
    state = _read_state(path)
    if not state:
        return {
            "version": VERSION,
            "status": "STARTING",
            "ready": False,
            "research_only": True,
            "orchestration_active": False,
            "automatic_production_promotion": False,
            "production_runtime_connected": False,
            "real_money_execution_authority": False,
            "wallet_authority": False,
        }
    state = dict(state)
    state["worker_thread_alive"] = bool(_worker and _worker.is_alive())
    return state


def _worker_loop(interval_seconds: int) -> None:
    while not _stop.wait(interval_seconds):
        try:
            with _lock:
                run_foundry_cycle()
        except Exception as exc:
            path = _data_path("foundry_orchestrator_state.json")
            current = _read_state(path)
            current.update({
                "version": VERSION,
                "status": "DEGRADED",
                "ready": False,
                "orchestration_active": True,
                "last_error": f"{type(exc).__name__}: {exc}",
                "last_error_at": _utc_now(),
                "automatic_production_promotion": False,
                "production_runtime_connected": False,
                "real_money_execution_authority": False,
                "wallet_authority": False,
            })
            _atomic_write(path, current)


def start_worker() -> dict[str, Any]:
    global _worker
    interval = int(os.environ.get("FOUNDRY_ORCHESTRATOR_INTERVAL_SECONDS", DEFAULT_INTERVAL_SECONDS))
    if interval < 60:
        raise ValueError("FOUNDRY_ORCHESTRATOR_INTERVAL_SECONDS must be >= 60")
    with _lock:
        initial = run_foundry_cycle()
        if _worker and _worker.is_alive():
            return initial
        _stop.clear()
        _worker = threading.Thread(
            target=_worker_loop,
            args=(interval,),
            daemon=True,
            name="phase24-foundry-orchestrator",
        )
        _worker.start()
    return initial


def stop_worker() -> None:
    _stop.set()