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
        momentum_acceleration=True,
        liquidity_usd=500000.0,
        liquidity_stable=True,
        liquidity_deteriorating=False,
        risk_grade="PASS",
        regime="TRENDING",
        setup_quality=0.95,
        expected_slippage_pct=0.005,
        expected_latency_ms=100,
        expected_after_cost_edge_pct=0.10,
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
