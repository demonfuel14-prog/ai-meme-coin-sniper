import json
from pathlib import Path

import pytest

import python.phase22_winrate_intelligence as p22


def rejected_state(path: Path, outcome="pending", price=1.0):
    payload = {
        "version": "phase22_counterfactual_v1",
        "records": [
            {
                "observed_at": "2026-09-30T00:00:00+00:00",
                "address": "A",
                "symbol": "A",
                "entry_reference_price": price,
                "score": 50,
                "liquidity_usd": 20000.0,
                "volume_24h_usd": 50000.0,
                "transactions_24h": 300,
                "counterfactual_stop_loss_price": price * 0.925,
                "counterfactual_take_profit_price": price * 1.20,
                "future_observations": 0,
                "outcome": outcome,
                "rejection_reasons": ["score_below_threshold"],
            }
        ],
    }
    path.write_text(json.dumps(payload), encoding="utf-8")


def sample_snapshot(price=1.0, observed_at="2026-09-30T00:01:00+00:00"):
    return {
        "observed_at": observed_at,
        "address": "A",
        "price": price,
        "score": 50,
        "liquidity_usd": 20000.0,
        "volume_24h_usd": 60000.0,
        "buys_24h": 200,
        "sells_24h": 100,
        "transactions_24h": 300,
        "volume_m5_usd": 10000.0,
        "volume_h1_usd": 40000.0,
        "price_change_m5_pct": 6.0,
        "price_change_h1_pct": 10.0,
        "txns_m5": {"buys": 20, "sells": 5},
        "txns_h1": {"buys": 100, "sells": 50},
        "pair_created_at_ms": 1790722800000,
        "fdv": 200000.0,
        "market_cap": 180000.0,
        "boosts_active": 1,
        "website_count": 1,
        "social_count": 2,
        "source": "test",
    }


def row(i, win, decision="rejected", score=50.0):
    return {
        "timestamp": f"2026-09-30T00:{i:02d}:00+00:00",
        "address": str(i),
        "decision": decision,
        "win": win,
        "features": {
            "score": score,
            "liquidity_usd": 20000.0 + i,
            "volume_24h_usd": 50000.0 + i * 100,
            "buy_sell_ratio": 2.0 if win else 1.0,
            "transactions_24h": 300.0 + i,
            "token_age_minutes": 10.0 + i,
            "price_change_m5_pct": 6.0 if win else -2.0,
            "price_change_h1_pct": 10.0 if win else -4.0,
            "volume_velocity_ratio_m5_vs_h1": 2.0 if win else 0.5,
            "buy_pressure_m5": 0.8 if win else 0.4,
            "liquidity_to_fdv": 0.1,
            "volume_to_liquidity": 3.0,
        },
        "rejection_reasons": ["score_below_threshold"],
    }


def test_step2_dedicated_observer_resolves_pending(tmp_path):
    cf = tmp_path / "cf.json"
    market = tmp_path / "market.json"
    rejected_state(cf)

    def fetcher(addresses, observed_at=None):
        assert addresses == ["A"]
        return {"A": sample_snapshot(1.21, observed_at)}

    result = p22.observe_pending_counterfactuals(
        counterfactual_path=cf,
        market_path=market,
        fetcher=fetcher,
        observed_at="2026-09-30T00:01:00+00:00",
    )
    assert result["resolved"] == 1
    state = json.loads(cf.read_text())
    assert state["records"][0]["outcome"] == "would_win"


def test_step3_horizon_censors_unresolved(tmp_path):
    cf = tmp_path / "cf.json"
    rejected_state(cf)
    result = p22.apply_counterfactual_observations(
        {},
        counterfactual_path=cf,
        observed_at="2026-09-30T07:00:00+00:00",
        horizon_minutes=360,
    )
    assert result["censored"] == 1
    assert json.loads(cf.read_text())["records"][0]["outcome"] == "censored"


def test_step4_market_snapshots_are_bounded(tmp_path):
    path = tmp_path / "market.json"
    token = {
        "address": "A", "price": 1.0, "score": 50,
        "liquidity": 20000, "volume_24h": 50000,
        "buys": 200, "sells": 100, "transactions": 300,
    }
    p22.record_market_snapshots([token], path=path, observed_at="2026-09-30T00:00:00+00:00")
    p22.record_market_snapshots([token], path=path, observed_at="2026-09-30T00:01:00+00:00")
    state = p22.load_market_state(path)
    assert len(state["tokens"]["A"]) == 2


def test_step5_acceleration_features():
    features = p22.temporal_features(sample_snapshot())
    assert features["volume_velocity_ratio_m5_vs_h1"] == pytest.approx(3.0)
    assert features["buy_pressure_m5"] == pytest.approx(0.8)


def test_step6_token_age_feature():
    features = p22.temporal_features(sample_snapshot())
    assert features["token_age_minutes"] is not None
    assert features["token_age_minutes"] >= 0


def test_step7_market_risk_proxies():
    features = p22.temporal_features(sample_snapshot())
    assert features["liquidity_to_fdv"] == pytest.approx(0.1)
    assert features["volume_to_liquidity"] == pytest.approx(3.0)
    assert features["social_presence_count"] == 3.0


def test_step8_winner_loser_fingerprints():
    rows = [row(i, i % 2 == 0) for i in range(20)]
    result = p22.feature_fingerprints(rows)
    assert any(x["feature"] == "buy_sell_ratio" for x in result)


def test_step9_rejection_reason_analysis():
    rows = [row(i, i % 2 == 0) for i in range(20)]
    result = p22.rejection_reason_analysis(rows)
    assert result[0]["reason"] == "score_below_threshold"
    assert result[0]["observations"] == 20


def test_step10_decision_matrix():
    rows = [
        row(0, True, "taken"),
        row(1, False, "taken"),
        row(2, True, "rejected"),
        row(3, False, "rejected"),
    ]
    matrix = p22.decision_matrix(rows)
    assert matrix == {
        "taken_winner": 1,
        "taken_loser": 1,
        "rejected_would_win": 1,
        "rejected_would_lose": 1,
    }


def test_step11_chronological_split_seals_holdout():
    rows = [row(i, i % 2 == 0) for i in range(50)]
    split = p22.chronological_split(rows)
    assert len(split["development"]) == 30
    assert len(split["validation"]) == 10
    assert len(split["sealed_holdout"]) == 10


def test_step12_leakage_guard_rejects_outcome_feature():
    rows = [row(0, True)]
    rows[0]["features"]["realized_pnl_usd"] = 5.0
    with pytest.raises(ValueError):
        p22.assert_no_temporal_leakage(rows)


def test_step13_feature_candidate_generation():
    rows = [row(i, i % 2 == 0) for i in range(40)]
    candidates = p22.generate_feature_candidates(rows)
    assert candidates
    assert all(x["direction"] in {"gte", "lte"} for x in candidates)


def test_step14_probability_model_is_research_only():
    rows = [row(i, i % 2 == 0, score=50 + (10 if i % 2 == 0 else 0)) for i in range(50)]
    model = p22.fit_probability_model(rows)
    assert model is not None
    assert model["research_only"] is True
    probability = p22.predict_probability(model, rows[0])
    assert probability is not None
    assert 0.0 <= probability <= 1.0


def test_step15_walk_forward_does_not_use_holdout():
    rows = [row(i, i % 2 == 0, score=50 + (10 if i % 2 == 0 else 0)) for i in range(50)]
    result = p22.walk_forward_probability_test(rows)
    assert result.get("sealed_holdout_used") is False


def test_step16_wilson_confidence_is_bounded():
    value = p22.wilson_lower_95(7, 10)
    assert 0.0 < value < 70.0


def test_step17_regime_conditioning():
    rows = [row(i, i % 2 == 0) for i in range(20)]
    regimes = p22.regime_analysis(rows)
    assert regimes
    assert sum(x["observations"] for x in regimes) == 20


def test_step18_shadow_recommendations_never_promote():
    rows = [row(i, i % 2 == 0, score=50 + (10 if i % 2 == 0 else 0)) for i in range(50)]
    result = p22.build_shadow_recommendations(rows)
    assert result["research_only"] is True
    assert result["production_champion_mutation_allowed"] is False
    assert result["automatic_production_promotion_allowed"] is False
    assert result["live_execution_allowed"] is False
    assert result["sealed_holdout_used_for_ranking"] is False


def test_step19_status_contract(tmp_path):
    cf = tmp_path / "cf.json"
    market = tmp_path / "market.json"
    research = tmp_path / "research.json"
    rejected_state(cf)
    s = p22.status(
        counterfactual_path=cf,
        market_path=market,
        research_path=research,
    )
    assert s["simulation_only"] is True
    assert s["probability_model_controls_entries"] is False
    assert s["live_execution_allowed"] is False


def test_step20_full_research_cycle(tmp_path):
    cf = tmp_path / "cf.json"
    research = tmp_path / "research.json"
    records = []
    for i in range(50):
        records.append({
            "observed_at": f"2026-09-30T00:{i:02d}:00+00:00",
            "address": str(i),
            "score": 50 + (10 if i % 2 == 0 else 0),
            "liquidity_usd": 20000 + i,
            "volume_24h_usd": 50000 + i * 100,
            "transactions_24h": 300 + i,
            "outcome": "would_win" if i % 2 == 0 else "would_lose",
            "rejection_reasons": ["score_below_threshold"],
            "phase22_features": row(i, i % 2 == 0)["features"],
        })
    cf.write_text(json.dumps({"records": records}), encoding="utf-8")
    payload = p22.run_research_cycle(
        closed_trades=[],
        counterfactual_path=cf,
        research_path=research,
    )
    assert payload["dataset_rows"] == 50
    assert payload["evidence_sha256"]
    assert payload["shadow_recommendations"]["sealed_holdout_used_for_ranking"] is False
