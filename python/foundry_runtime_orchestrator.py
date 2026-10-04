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
from python.foundry_live_research import run_live_research_cycle

VERSION = "phase24_foundry_runtime_orchestrator_v2"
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

    research = run_live_research_cycle(
        evidence_root=store_path.parent,
        store_path=store_path,
        checkpoint_path=(
            state_path.parent
            / "foundry_research_pipeline_checkpoint.json"
        ),
        runtime_state_path=(
            state_path.parent
            / "foundry_live_research_state.json"
        ),
        generation=generation,
        target_active_population=target,
        plan=plan,
    )

    next_generation = int(
        research.get("next_generation", generation)
    )

    hq = build_strategy_hq_snapshot(store_path)
    cycle_count = int(previous.get("cycle_count", 0)) + 1
    state = {
        "version": VERSION,
        "status": "READY",
        "ready": True,
        "research_only": True,
        "orchestration_active": True,
        "generation": next_generation,
        "research_generation_evaluated": generation,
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
        "research_pipeline_active": True,
        "research_stage": "AUTONOMOUS_RESEARCH",
        "evidence_source_count": int(
            research.get("source_count", 0)
        ),
        "evidence_record_count": int(
            research.get("evidence_record_count", 0)
        ),
        "independent_opportunities": int(
            research.get("independent_opportunities", 0)
        ),
        "research_work_backlog": int(
            research.get("work_backlog", 0)
        ),
        "opportunities_processed_this_cycle": int(
            research.get(
                "opportunities_processed_this_cycle",
                0,
            )
        ),
        "candidate_evaluations_this_cycle": int(
            research.get(
                "candidate_evaluations_this_cycle",
                0,
            )
        ),
        "counterfactual_outcomes_this_cycle": int(
            research.get(
                "counterfactual_outcomes_this_cycle",
                0,
            )
        ),
        "closed_counterfactual_trades_this_cycle": int(
            research.get(
                "closed_counterfactual_trades_this_cycle",
                0,
            )
        ),
        "candidate_actions_this_cycle": dict(
            research.get("candidate_actions_this_cycle", {})
        ),
        "candidate_cycle_stats": dict(
            research.get("candidate_cycle_stats", {})
        ),
        "missing_features_this_cycle": dict(
            research.get("missing_features_this_cycle", {})
        ),
        "rejection_reasons_this_cycle": dict(
            research.get("rejection_reasons_this_cycle", {})
        ),
        "market_paths_available": int(
            research.get("market_paths_available", 0)
        ),
        "validation_candidates": int(
            research.get("validation_candidates", 0)
        ),
        "sealed_testing_candidates": int(
            research.get("sealed_testing_candidates", 0)
        ),
        "qualified_candidates": int(
            research.get("qualified_candidates", 0)
        ),
        "rejected_candidates": int(
            research.get("rejected_candidates", 0)
        ),
        "generation_advance_ready": bool(
            research.get("generation_advance_ready", False)
        ),
        # Persist the exact leaderboard contract used by Strategy HQ so
        # production telemetry can prove strategy-level attribution instead
        # of inferring it from aggregate closed-trade counts.
        "leaderboard_top_candidates": hq.get("top_candidates", []),
        "leaderboard_top_strategy": (
            hq.get("top_candidates", [])[0]
            if hq.get("top_candidates")
            else None
        ),
        "research": research,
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
    startup_delay = int(os.environ.get("FOUNDRY_ORCHESTRATOR_STARTUP_DELAY_SECONDS", "10"))
    if startup_delay < 0:
        startup_delay = 0
    if _stop.wait(startup_delay):
        return
    while not _stop.is_set():
        try:
            with _lock:
                cycle_state = run_foundry_cycle()
                print(
                    "Phase 24 Foundry cycle: "
                    f"{cycle_state.get('status')} "
                    f"generation={cycle_state.get('generation')} "
                    f"cycle={cycle_state.get('cycle_count')} "
                    f"candidates={cycle_state.get('candidate_population')} "
                    f"evaluations={cycle_state.get('candidate_evaluations_this_cycle')} "
                    f"outcomes={cycle_state.get('counterfactual_outcomes_this_cycle')} "
                    f"closed_trades={cycle_state.get('closed_counterfactual_trades_this_cycle')} "
                    f"backlog={cycle_state.get('research', {}).get('work_backlog')} "
                    f"selected={cycle_state.get('research', {}).get('selected_opportunity_ids_this_cycle')} "
                    f"selected_times={cycle_state.get('research', {}).get('selected_opportunity_times_this_cycle')} "
                    f"actions={cycle_state.get('candidate_actions_this_cycle')} "
                    f"top5_activity={[(row.get('strategy_id'), (cycle_state.get('candidate_cycle_stats') or {}).get(row.get('strategy_id'), {})) for row in (cycle_state.get('leaderboard_top_candidates') or [])[:5]]} "
                    f"missing={cycle_state.get('missing_features_this_cycle')} "
                    f"reasons={cycle_state.get('rejection_reasons_this_cycle')} "
                    f"leaderboard_top5_summary={[(row.get('strategy_id'), (row.get('genome') or {}).get('family'), row.get('status'), row.get('leaderboard_metrics') or {}, row.get('qualification_metrics') or {}) for row in (cycle_state.get('leaderboard_top_candidates') or [])[:5]]}"
                )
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
            print(
                "Phase 24 Foundry cycle error: "
                + current["last_error"]
            )
        if _stop.wait(interval_seconds):
            return


def start_worker() -> dict[str, Any]:
    global _worker
    interval = int(os.environ.get("FOUNDRY_ORCHESTRATOR_INTERVAL_SECONDS", DEFAULT_INTERVAL_SECONDS))
    if interval < 60:
        raise ValueError("FOUNDRY_ORCHESTRATOR_INTERVAL_SECONDS must be >= 60")
    with _lock:
        if _worker and _worker.is_alive():
            return status()
        _stop.clear()
        _worker = threading.Thread(
            target=_worker_loop,
            args=(interval,),
            daemon=True,
            name="phase24-foundry-orchestrator",
        )
        _worker.start()
    return status()


def stop_worker() -> None:
    _stop.set()