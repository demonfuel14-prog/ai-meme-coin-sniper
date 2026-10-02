from python.foundry_runtime_orchestrator import (
    run_foundry_cycle,
)


def test_orchestrator_runs_live_research_without_production_authority(
    tmp_path,
):
    store = tmp_path / "foundry_strategy_store.json"
    state = tmp_path / "foundry_orchestrator_state.json"

    result = run_foundry_cycle(
        store_path=store,
        state_path=state,
        target_active_population=240,
    )

    assert result["status"] == "READY"
    assert result["research_only"] is True
    assert result["research_pipeline_active"] is True
    assert result["research_stage"] == "AUTONOMOUS_RESEARCH"
    assert result["candidate_population"] == 240
    assert result["strategy_store_count"] == 240

    assert result["automatic_production_promotion"] is False
    assert result["production_runtime_connected"] is False
    assert result["wallet_authority"] is False
    assert result["real_money_execution_authority"] is False

    research = result["research"]

    assert research["status"] == "READY"
    assert research["research_only"] is True
    assert research["pipeline_active"] is True
    assert research["candidate_population"] == 240

    # Empty isolated test directory must not fabricate evidence.
    assert research["independent_opportunities"] == 0
    assert research["qualified_candidates"] == 0