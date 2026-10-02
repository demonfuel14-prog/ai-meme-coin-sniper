from python.foundry_runtime_orchestrator import run_foundry_cycle, status
from python.foundry_strategy_store import load_store


def test_foundry_runtime_orchestrator_seeds_bounded_research_only_population(tmp_path):
    store = tmp_path / "store.json"
    state = tmp_path / "state.json"
    first = run_foundry_cycle(store_path=store, state_path=state, target_active_population=15)
    second = run_foundry_cycle(store_path=store, state_path=state, target_active_population=15)
    assert first["ready"] is True
    assert first["candidate_population"] == 15
    assert first["new_candidates_seeded"] == 15
    assert second["new_candidates_seeded"] == 0
    assert second["cycle_count"] == 2
    assert len(load_store(store)["strategies"]) == 15
    report = status(state)
    assert report["automatic_production_promotion"] is False
    assert report["production_runtime_connected"] is False
    assert report["real_money_execution_authority"] is False
    assert report["wallet_authority"] is False
    assert report["seed_candidates_are_not_qualified"] is True