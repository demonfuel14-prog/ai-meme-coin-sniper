import json
from pathlib import Path

from dashboard import app
from python.phase21_overnight_research import cycle, status


def _trade(pnl, liquidity=20000, score=70, transactions=300, buys=180, sells=120):
    return {
        "realized_pnl_usd": pnl,
        "liquidity_at_entry": liquidity,
        "score_at_entry": score,
        "transactions_at_entry": transactions,
        "buys_at_entry": buys,
        "sells_at_entry": sells,
    }


def test_phase21_status_exposes_dashboard_improvement_metrics(tmp_path):
    history = tmp_path / "history.json"
    state = tmp_path / "state.json"
    board = tmp_path / "board.json"
    trades = []
    for i in range(150):
        # Higher-liquidity rows are deliberately stronger so research can
        # identify an eligible filter without touching production behavior.
        good = i % 3 != 0
        trades.append(_trade(8 if good else -5, liquidity=40000 if good else 12000, score=75 if good else 60))
    history.write_text(json.dumps({"closed_trades": trades}), encoding="utf-8")
    result = cycle(history, state, board)
    assert result["simulation_only"] is True

    # status() uses production paths, so validate the persisted shape directly
    # and validate the public function's safety contract independently.
    saved = json.loads(state.read_text(encoding="utf-8"))
    assert "baseline_validation" in saved
    assert "research_champion" in saved
    assert saved["holdout_used_for_ranking"] is False

    public = status()
    required = {
        "paper_win_rate",
        "baseline_validation_win_rate",
        "validation_win_rate",
        "win_rate_improvement_pct_points",
        "wilson_lower_95",
        "profit_factor",
        "expectancy",
        "max_drawdown",
        "generalization_gap_pct",
        "research_filters",
        "feature_completeness",
        "top_candidates",
        "target_win_rate_pct",
        "confidence_target_reached",
        "cycle_count",
    }
    assert required.issubset(public)
    assert public["simulation_only"] is True
    assert public["production_champion_mutation_allowed"] is False
    assert public["automatic_production_promotion_allowed"] is False
    assert public["live_execution_allowed"] is False


def test_dashboard_contains_phase21_improvement_panel_and_read_only_api():
    source = Path("dashboard.py").read_text(encoding="utf-8-sig")
    assert '@app.route("/api/phase21-research")' in source
    assert 'id="phase21ResearchPanel"' in source
    assert "CURRENT PAPER WIN RATE" in source
    assert "RESEARCH CHAMPION WIN RATE" in source
    assert "WIN-RATE IMPROVEMENT" in source
    assert "95% CONFIDENCE FLOOR" in source
    assert "PROGRESS TOWARD &gt;50% VALIDATED WIN RATE" in source
    assert "BEST ENTRY FILTER" in source
    assert "RESEARCH CYCLES" in source
    assert "GENERALIZATION GAP" in source
    assert "LIQUIDITY FEATURE COVERAGE" in source
    assert 'id="p21CandidateTable"' in source
    assert "RESEARCH ONLY" in source
    assert "SEPARATE FROM PRODUCTION" in source
    assert 'fetch("/api/phase21-research"' in source
    assert "updatePhase21Research();" in source

    client = app.test_client()
    response = client.get("/api/phase21-research")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["simulation_only"] is True
    assert payload["production_champion_mutation_allowed"] is False
