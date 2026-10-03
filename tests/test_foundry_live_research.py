from pathlib import Path
from types import SimpleNamespace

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