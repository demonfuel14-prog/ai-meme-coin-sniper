from pathlib import Path
from types import SimpleNamespace

import pytest

from python.foundry_live_research import (
    _snapshot_from_context,
    run_live_research_cycle,
    safety_manifest,
)
from python.foundry_research_swarm import (
    build_research_swarm,
)
from python.foundry_strategy_store import (
    load_store,
)


def test_live_research_safety_manifest():
    manifest = safety_manifest()

    assert manifest["research_only"] is True
    assert manifest["independent_opportunity_accounting"] is True
    assert manifest["leakage_safe_intelligence"] is True
    assert manifest["counterfactual_execution"] is True
    assert manifest["walk_forward_validation"] is True
    assert manifest["sealed_forward_validation"] is True
    assert (
        manifest[
            "sealed_forward_requires_post_candidate_evidence"
        ]
        is True
    )
    assert manifest["torture_chamber"] is True
    assert manifest["qualification_gate"] is True
    assert manifest["automatic_production_promotion"] is False
    assert manifest["production_runtime_connected"] is False
    assert manifest["wallet_authority"] is False
    assert manifest["real_money_execution_authority"] is False


def test_context_converts_to_candidate_snapshot_without_future_data():
    context = SimpleNamespace(
        opportunity_id="opp-1",
        correlation_group_id="corr-1",
        context_id="ctx-1",
        decision_at="2026-10-01T00:00:00+00:00",
        decision_features={
            "score": 70,
            "liquidity_usd": 50000.0,
            "buy_pressure": 0.65,
        },
    )

    snapshot = _snapshot_from_context(context)

    assert snapshot.opportunity_id == "opp-1"
    assert snapshot.correlation_group_id == "corr-1"
    assert snapshot.context_id == "ctx-1"
    assert snapshot.base_score == 70.0
    assert snapshot.liquidity_usd == 50000.0
    assert snapshot.buy_pressure == 0.65


def test_empty_evidence_cycle_is_safe_and_non_authoritative(tmp_path):
    store = tmp_path / "foundry_strategy_store.json"
    checkpoint = tmp_path / "foundry_research_pipeline_checkpoint.json"
    state = tmp_path / "foundry_live_research_state.json"

    plan = build_research_swarm(
        generation=0,
        target_active_population=240,
    )

    telemetry = run_live_research_cycle(
        evidence_root=tmp_path,
        store_path=store,
        checkpoint_path=checkpoint,
        runtime_state_path=state,
        generation=0,
        target_active_population=240,
        plan=plan,
    )

    assert telemetry["status"] == "READY"
    assert telemetry["research_only"] is True
    assert telemetry["pipeline_active"] is True
    assert telemetry["candidate_population"] == 240
    assert telemetry["source_count"] == 0
    assert telemetry["evidence_record_count"] == 0
    assert telemetry["independent_opportunities"] == 0
    assert telemetry["qualified_candidates"] == 0
    assert telemetry["closed_counterfactual_trades_this_cycle"] == 0
    assert len(telemetry["candidate_cycle_stats"]) == 240
    assert all(
        row["evaluations"] == 0 and row["closed_trades"] == 0
        for row in telemetry["candidate_cycle_stats"].values()
    )
    assert telemetry["automatic_production_promotion"] is False
    assert telemetry["production_runtime_connected"] is False
    assert telemetry["wallet_authority"] is False
    assert telemetry["real_money_execution_authority"] is False

    assert checkpoint.exists()
    assert state.exists()


def test_empty_cycle_does_not_fabricate_strategy_qualification(tmp_path):
    store = tmp_path / "foundry_strategy_store.json"
    checkpoint = tmp_path / "foundry_research_pipeline_checkpoint.json"
    state = tmp_path / "foundry_live_research_state.json"

    plan = build_research_swarm(
        generation=0,
        target_active_population=240,
    )

    run_live_research_cycle(
        evidence_root=tmp_path,
        store_path=store,
        checkpoint_path=checkpoint,
        runtime_state_path=state,
        generation=0,
        target_active_population=240,
        plan=plan,
    )

    strategies = load_store(store).get(
        "strategies",
        {},
    )

    # The live research layer does not fabricate seed records.
    # The orchestrator remains responsible for seeding the Store.
    assert strategies == {}

def test_dashboard_performance_counts_forward_closed_trade_without_training_it():
    import python.foundry_live_research as live

    training = {
        "opportunity_id": "train-1",
        "outcome_id": "train-out-1",
        "strategy_id": "candidate-1",
        "decision": "REJECT",
        "status": "not_entered",
        "realized_pnl_usd": 0.0,
        "total_fees_usd": 0.0,
        "scope": "training",
    }
    forward = {
        "opportunity_id": "forward-1",
        "outcome_id": "forward-out-1",
        "strategy_id": "candidate-1",
        "decision": "ENTER",
        "status": "closed",
        "realized_pnl_usd": 4.25,
        "total_fees_usd": 0.31,
        "scope": "forward",
    }

    training_perf = live._performance([training], "candidate-1")
    display_perf = live._performance([training, forward], "candidate-1")

    assert training_perf["executed_trades"] == 0
    assert training_perf["total_net_pnl_usd"] == 0.0
    assert display_perf["executed_trades"] == 1
    assert display_perf["wins"] == 1
    assert display_perf["win_rate_pct"] == 100.0
    assert display_perf["total_net_pnl_usd"] == pytest.approx(4.25)
    assert display_perf["profit_factor"] == float("inf")


def test_stable_evidence_retries_when_source_changes_during_read(monkeypatch, tmp_path):
    import python.foundry_live_research as live

    attempts = {"count": 0}

    monkeypatch.setattr(live, "discover_sources", lambda root: ())
    monkeypatch.setattr(live, "deduplicate_sources", lambda sources: ())

    def racing_reader(_sources):
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise RuntimeError("Historical ingestion mutated its source.")
        return iter(())

    monkeypatch.setattr(live, "iter_deduplicated_evidence", racing_reader)

    assert live._load_stable_evidence(tmp_path, max_attempts=2) == ()
    assert attempts["count"] == 2
