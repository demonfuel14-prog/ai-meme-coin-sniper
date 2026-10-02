from __future__ import annotations

from dataclasses import replace

import pytest

from python.foundry_candidate_evaluation import (
    CandidateAction,
    build_correlated_evidence_accounting,
    build_feature_snapshot,
    build_feature_snapshot_from_mapping,
    evaluate_candidate,
    evaluate_swarm_on_opportunity,
    evaluation_engine_manifest,
    feature_snapshot_fingerprint,
    validate_evaluation_batch,
)

from python.foundry_research_swarm import (
    build_research_swarm,
    candidates_for_family,
)

from python.foundry_strategy_genome import (
    evolve_parameters,
    genome_fingerprint,
)


def good_snapshot(
    *,
    opportunity_id: str = "opp_001",
    correlation_group_id: str = "corr_001",
    context_id: str = "ctx_001",
):
    return build_feature_snapshot(
        opportunity_id=opportunity_id,
        correlation_group_id=correlation_group_id,
        context_id=context_id,
        decision_at="2026-10-01T09:00:10+00:00",
        base_score=95.0,
        confirmation_count=6,
        breakout=True,
        pullback=False,
        buy_pressure=0.95,
        confirmation_quality=95.0,
        momentum_acceleration=True,
        buy_pressure_5m=0.80,
        price_change_5m_pct=8.0,
        price_change_1m_pct=5.0,
        liquidity_usd=500000.0,
        liquidity_stable=True,
        liquidity_deteriorating=False,
        liquidity_quality_score=90.0,
        risk_grade="PASS",
        risk_score=10.0,
        regime="TRENDING",
        setup_quality=95.0,
        same_regime_open_positions=0,
        expected_slippage_pct=0.005,
        expected_round_trip_cost_pct=0.01,
        expected_latency_ms=100,
        expected_after_cost_edge_pct=0.10,
        volume_velocity_ratio_m5_vs_h1=2.0,
        token_age_minutes=120.0,
        transactions_24h=500,
    )


def test_snapshot_normalizes_utc():
    snapshot = good_snapshot()

    assert (
        snapshot.decision_at
        == "2026-10-01T09:00:10Z"
    )


def test_naive_timestamp_rejected():
    with pytest.raises(ValueError):
        build_feature_snapshot(
            opportunity_id="opp",
            correlation_group_id="corr",
            context_id="ctx",
            decision_at="2026-10-01T09:00:10",
        )


def test_snapshot_fingerprint_deterministic():
    first = good_snapshot()
    second = good_snapshot()

    assert (
        feature_snapshot_fingerprint(first)
        == feature_snapshot_fingerprint(second)
    )


def test_outcome_feature_rejected():
    payload = {
        "opportunity_id": "opp",
        "correlation_group_id": "corr",
        "context_id": "ctx",
        "decision_at": "2026-10-01T09:00:10Z",
        "realized_pnl": 50.0,
    }

    with pytest.raises(ValueError):
        build_feature_snapshot_from_mapping(
            payload
        )


def test_future_price_rejected():
    payload = {
        "opportunity_id": "opp",
        "correlation_group_id": "corr",
        "context_id": "ctx",
        "decision_at": "2026-10-01T09:00:10Z",
        "future_price": 2.0,
    }

    with pytest.raises(ValueError):
        build_feature_snapshot_from_mapping(
            payload
        )


def test_unknown_feature_rejected():
    payload = {
        "opportunity_id": "opp",
        "correlation_group_id": "corr",
        "context_id": "ctx",
        "decision_at": "2026-10-01T09:00:10Z",
        "made_up_feature": 123,
    }

    with pytest.raises(ValueError):
        build_feature_snapshot_from_mapping(
            payload
        )


def test_missing_score_produces_wait_or_reject_not_enter():
    plan = build_research_swarm(
        target_active_population=15
    )

    snapshot = build_feature_snapshot(
        opportunity_id="opp",
        correlation_group_id="corr",
        context_id="ctx",
        decision_at="2026-10-01T09:00:10Z",
    )

    evaluation = evaluate_candidate(
        plan.candidates[0],
        snapshot,
    )

    assert (
        evaluation.action
        != CandidateAction.ENTER.value
    )

    assert (
        "base_score"
        in evaluation.missing_required_features
    )


def test_low_score_rejects():
    plan = build_research_swarm(
        target_active_population=15
    )

    snapshot = replace(
        good_snapshot(),
        base_score=0.0,
    )

    evaluation = evaluate_candidate(
        plan.candidates[0],
        snapshot,
    )

    assert (
        evaluation.action
        == CandidateAction.REJECT.value
    )

    assert (
        "base_score_below_threshold"
        in evaluation.reasons
    )


def test_candidate_evaluation_is_deterministic():
    plan = build_research_swarm(
        target_active_population=15
    )

    candidate = plan.candidates[0]
    snapshot = good_snapshot()

    first = evaluate_candidate(
        candidate,
        snapshot,
    )

    second = evaluate_candidate(
        candidate,
        snapshot,
    )

    assert first == second


def test_candidate_never_claims_independent_sample():
    plan = build_research_swarm(
        target_active_population=15
    )

    evaluation = evaluate_candidate(
        plan.candidates[0],
        good_snapshot(),
    )

    assert (
        evaluation.independent_market_sample_contribution
        == 0
    )

    assert (
        evaluation.correlated_strategy_decision_contribution
        == 1
    )


def test_candidate_has_no_production_authority():
    plan = build_research_swarm(
        target_active_population=15
    )

    evaluation = evaluate_candidate(
        plan.candidates[0],
        good_snapshot(),
    )

    assert (
        evaluation.production_authority
        is False
    )


def test_240_candidates_one_independent_opportunity():
    plan = build_research_swarm(
        target_active_population=240
    )

    batch = evaluate_swarm_on_opportunity(
        plan,
        good_snapshot(),
    )

    assert (
        batch.independent_market_sample_count
        == 1
    )

    assert (
        batch.candidate_decision_count
        == 240
    )

    assert (
        batch.correlated_candidate_decision_count
        == 240
    )

    assert (
        batch.unique_ruleset_count
        == 240
    )


def test_batch_valid():
    plan = build_research_swarm(
        target_active_population=240
    )

    batch = evaluate_swarm_on_opportunity(
        plan,
        good_snapshot(),
    )

    assert (
        validate_evaluation_batch(batch)
        == ()
    )


def test_all_evaluations_share_opportunity():
    plan = build_research_swarm(
        target_active_population=240
    )

    batch = evaluate_swarm_on_opportunity(
        plan,
        good_snapshot(),
    )

    assert {
        item.opportunity_id
        for item
        in batch.candidate_evaluations
    } == {
        "opp_001"
    }


def test_all_evaluations_share_correlation_group():
    plan = build_research_swarm(
        target_active_population=240
    )

    batch = evaluate_swarm_on_opportunity(
        plan,
        good_snapshot(),
    )

    assert {
        item.correlation_group_id
        for item
        in batch.candidate_evaluations
    } == {
        "corr_001"
    }


def test_fixed_vs_trailing_share_opportunity():
    plan = build_research_swarm(
        target_active_population=240
    )

    batch = evaluate_swarm_on_opportunity(
        plan,
        good_snapshot(),
    )

    fixed_family = {
        item.candidate_id
        for item
        in candidates_for_family(
            plan,
            "fixed_vs_trailing",
        )
    }

    evaluations = [
        item
        for item
        in batch.candidate_evaluations
        if item.candidate_id
        in fixed_family
    ]

    architectures = {
        candidate.genome.exit.architecture
        for candidate
        in candidates_for_family(
            plan,
            "fixed_vs_trailing",
        )
    }

    assert architectures == {
        "FIXED",
        "TRAILING_PROFIT",
        "TRAILING_STOP",
        "HYBRID",
    }

    assert {
        item.opportunity_id
        for item
        in evaluations
    } == {
        "opp_001"
    }

    assert {
        item.correlation_group_id
        for item
        in evaluations
    } == {
        "corr_001"
    }


def test_duplicate_batch_does_not_inflate_accounting():
    plan = build_research_swarm(
        target_active_population=240
    )

    batch = evaluate_swarm_on_opportunity(
        plan,
        good_snapshot(),
    )

    accounting = (
        build_correlated_evidence_accounting(
            [
                batch,
                batch,
                batch,
            ]
        )
    )

    assert (
        accounting.independent_market_opportunities
        == 1
    )

    assert (
        accounting.unique_candidate_evaluations
        == 240
    )

    assert (
        accounting.correlated_candidate_decisions
        == 240
    )

    assert (
        accounting.duplicated_batch_inputs_ignored
        == 2
    )


def test_two_opportunities_count_as_two():
    plan = build_research_swarm(
        target_active_population=240
    )

    first = evaluate_swarm_on_opportunity(
        plan,
        good_snapshot(),
    )

    second = evaluate_swarm_on_opportunity(
        plan,
        good_snapshot(
            opportunity_id="opp_002",
            correlation_group_id="corr_002",
            context_id="ctx_002",
        ),
    )

    accounting = (
        build_correlated_evidence_accounting(
            [
                first,
                second,
            ]
        )
    )

    assert (
        accounting.independent_market_opportunities
        == 2
    )

    assert (
        accounting.unique_candidate_evaluations
        == 480
    )


def test_conflicting_context_for_same_opportunity_blocked():
    plan = build_research_swarm(
        target_active_population=15
    )

    first = evaluate_swarm_on_opportunity(
        plan,
        good_snapshot(),
    )

    second = evaluate_swarm_on_opportunity(
        plan,
        good_snapshot(
            opportunity_id="opp_001",
            correlation_group_id="corr_conflict",
            context_id="ctx_conflict",
        ),
    )

    with pytest.raises(ValueError):
        build_correlated_evidence_accounting(
            [
                first,
                second,
            ]
        )


def test_actions_are_enter_wait_reject_only():
    plan = build_research_swarm(
        target_active_population=240
    )

    batch = evaluate_swarm_on_opportunity(
        plan,
        good_snapshot(),
    )

    actions = {
        item.action
        for item
        in batch.candidate_evaluations
    }

    assert actions.issubset(
        {
            "ENTER",
            "WAIT",
            "REJECT",
        }
    )


def test_manifest_production_authority_disabled():
    manifest = evaluation_engine_manifest()

    assert all(
        value is False
        for value
        in manifest["authority"].values()
    )


def test_manifest_candidate_decisions_are_correlated():
    rules = evaluation_engine_manifest()[
        "evidence_rules"
    ]

    assert (
        rules[
            "candidate_decisions_are_correlated"
        ]
        is True
    )

    assert (
        rules[
            "candidate_decisions_contribute_zero_independent_samples"
        ]
        is True
    )


def test_manifest_blocks_outcome_features():
    rules = evaluation_engine_manifest()[
        "evidence_rules"
    ]

    assert (
        rules[
            "outcome_features_forbidden_at_decision_time"
        ]
        is True
    )


def _candidate_with(**parameters):
    candidate = build_research_swarm(target_active_population=15).candidates[0]
    genome = evolve_parameters(candidate.genome, parameters)
    return replace(candidate, genome=genome, genome_fingerprint=genome_fingerprint(genome))


@pytest.mark.parametrize(
    "parameters,snapshot_change,reason",
    [
        ({"entry.min_confirmation_quality": 90.0}, {"confirmation_quality": 80.0}, "confirmation_quality_below_threshold"),
        ({"momentum.min_buy_pressure_5m": 0.70}, {"buy_pressure_5m": 0.60}, "buy_pressure_5m_below_threshold"),
        ({"momentum.min_price_change_5m_pct": 7.5}, {"price_change_5m_pct": 5.0}, "price_change_5m_below_threshold"),
        ({"momentum.max_price_change_1m_pct": 20.0}, {"price_change_1m_pct": 30.0}, "price_change_1m_above_chase_limit"),
        ({"liquidity.min_quality_score": 80.0}, {"liquidity_quality_score": 70.0}, "liquidity_quality_below_threshold"),
        ({"risk.max_risk_score": 20.0}, {"risk_score": 30.0}, "risk_score_above_threshold"),
        ({"sizing.min_setup_quality_score": 80.0}, {"setup_quality": 70.0}, "setup_quality_below_threshold"),
        ({"portfolio.max_same_regime_positions": 2}, {"same_regime_open_positions": 2}, "same_regime_position_cap_reached"),
        ({"execution.max_expected_round_trip_cost_pct": 0.03}, {"expected_round_trip_cost_pct": 0.05}, "expected_round_trip_cost_too_high"),
    ],
)
def test_new_profitability_dimensions_are_real_candidate_gates(parameters, snapshot_change, reason):
    candidate = _candidate_with(**parameters)
    snapshot = replace(good_snapshot(), **snapshot_change)
    evaluation = evaluate_candidate(candidate, snapshot)
    assert evaluation.action == CandidateAction.REJECT.value
    assert reason in evaluation.reasons


def test_edge_to_cost_ratio_rejects_marginal_after_cost_edge():
    candidate = _candidate_with(**{"execution.min_edge_to_cost_ratio": 2.0})
    snapshot = replace(
        good_snapshot(),
        expected_round_trip_cost_pct=0.03,
        expected_after_cost_edge_pct=0.05,
    )
    evaluation = evaluate_candidate(candidate, snapshot)
    assert evaluation.action == CandidateAction.REJECT.value
    assert "edge_to_cost_ratio_below_threshold" in evaluation.reasons


def test_edge_to_cost_ratio_accepts_sufficient_after_cost_edge():
    candidate = _candidate_with(**{"execution.min_edge_to_cost_ratio": 2.0})
    snapshot = replace(
        good_snapshot(),
        expected_round_trip_cost_pct=0.03,
        expected_after_cost_edge_pct=0.07,
    )
    evaluation = evaluate_candidate(candidate, snapshot)
    assert "edge_to_cost_ratio_below_threshold" not in evaluation.reasons


@pytest.mark.parametrize(
    "parameters,snapshot_change,reason",
    [
        ({"entry.min_volume_velocity_ratio": 1.5}, {"volume_velocity_ratio_m5_vs_h1": 1.0}, "volume_velocity_below_threshold"),
        ({"entry.min_transactions_24h": 200}, {"transactions_24h": 100}, "transactions_24h_below_threshold"),
        ({"entry.min_token_age_minutes": 60.0}, {"token_age_minutes": 30.0}, "token_too_new"),
        ({"entry.max_token_age_minutes": 60.0}, {"token_age_minutes": 120.0}, "token_too_old"),
    ],
)
def test_activity_and_age_dimensions_are_real_candidate_gates(parameters, snapshot_change, reason):
    candidate = _candidate_with(**parameters)
    snapshot = replace(good_snapshot(), **snapshot_change)
    evaluation = evaluate_candidate(candidate, snapshot)
    assert evaluation.action == CandidateAction.REJECT.value
    assert reason in evaluation.reasons
