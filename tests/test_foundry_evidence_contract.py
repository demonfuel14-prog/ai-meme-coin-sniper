from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
import json

import pytest

from python.foundry_evidence_contract import (
    CONTRACT_VERSION,
    DEFAULT_OPPORTUNITY_BUCKET_SECONDS,
    EvidenceRole,
    IndependenceClass,
    build_correlation_group_id,
    build_market_opportunity,
    build_opportunity_id,
    build_opportunity_outcome,
    build_provenance_ref,
    build_source_snapshot_id,
    build_strategy_decision,
    classify_source_path,
    contract_manifest,
    format_utc_timestamp,
    may_count_as_independent_market_opportunity,
    opportunity_bucket_start,
    parse_utc_timestamp,
    source_policy,
    stable_hash,
    validate_feature_availability,
)


TOKEN = "AbCdEf123456789SolanaAddress"
T0 = "2026-10-01T09:03:23.123456+00:00"


def test_contract_version():
    assert (
        CONTRACT_VERSION
        == "phase24_foundry_evidence_lake_contract_v1"
    )


def test_bucket_size():
    assert DEFAULT_OPPORTUNITY_BUCKET_SECONDS == 60


def test_timestamp_normalization():
    assert (
        format_utc_timestamp(
            "2026-10-01T04:03:23-05:00"
        )
        == "2026-10-01T09:03:23Z"
    )


def test_naive_timestamp_rejected():
    with pytest.raises(
        ValueError,
        match="timezone-aware",
    ):
        parse_utc_timestamp(
            "2026-10-01T09:03:23"
        )


def test_bucket_start():
    assert opportunity_bucket_start(T0) == datetime(
        2026,
        10,
        1,
        9,
        3,
        0,
        tzinfo=timezone.utc,
    )


def test_same_token_same_minute_same_opportunity():
    a = build_opportunity_id(
        TOKEN,
        "2026-10-01T09:03:01Z",
    )

    b = build_opportunity_id(
        TOKEN,
        "2026-10-01T09:03:59.999Z",
    )

    assert a == b


def test_next_minute_new_opportunity():
    a = build_opportunity_id(
        TOKEN,
        "2026-10-01T09:03:59Z",
    )

    b = build_opportunity_id(
        TOKEN,
        "2026-10-01T09:04:00Z",
    )

    assert a != b


def test_different_token_new_opportunity():
    assert (
        build_opportunity_id(
            TOKEN,
            T0,
        )
        != build_opportunity_id(
            TOKEN + "2",
            T0,
        )
    )


def test_strategy_identity_does_not_change_opportunity():
    opportunity = build_opportunity_id(
        TOKEN,
        T0,
    )

    first = build_strategy_decision(
        opportunity_id=opportunity,
        strategy_id="momentum_lab_1",
        decision="ENTER",
        decided_at="2026-10-01T09:03:30Z",
    )

    second = build_strategy_decision(
        opportunity_id=opportunity,
        strategy_id="pullback_lab_9000",
        decision="REJECT",
        decided_at="2026-10-01T09:03:30Z",
    )

    assert first.opportunity_id == second.opportunity_id
    assert first.decision_id != second.decision_id

    assert (
        first.independent_market_observation
        is False
    )


def test_10000_strategies_still_one_opportunity():
    opportunity = build_opportunity_id(
        TOKEN,
        T0,
    )

    ids = {
        build_strategy_decision(
            opportunity_id=opportunity,
            strategy_id=f"strategy_{index}",
            decision=(
                "ENTER"
                if index % 3 == 0
                else "WAIT"
                if index % 3 == 1
                else "REJECT"
            ),
            decided_at="2026-10-01T09:03:30Z",
        ).opportunity_id
        for index in range(10_000)
    }

    assert ids == {opportunity}


def test_correlation_group_same_window():
    a = build_correlation_group_id(
        TOKEN,
        "2026-10-01T09:03:05Z",
    )

    b = build_correlation_group_id(
        TOKEN,
        "2026-10-01T09:03:55Z",
    )

    assert a == b
    assert a.startswith("corr_")


def test_only_market_observation_is_primary():
    assert may_count_as_independent_market_opportunity(
        EvidenceRole.MARKET_OBSERVATION
    )

    for role in EvidenceRole:
        if role == EvidenceRole.MARKET_OBSERVATION:
            continue

        assert not may_count_as_independent_market_opportunity(
            role
        )


def test_counterfactual_not_independent():
    policy = source_policy(
        EvidenceRole.COUNTERFACTUAL_EVIDENCE
    )

    assert (
        policy.independence_class
        == IndependenceClass.COUNTERFACTUAL
    )

    assert policy.may_be_counterfactual
    assert not policy.may_define_opportunity


def test_phase23_archive_derived():
    role = classify_source_path(
        "/data/phase23_strategy_archive.json"
    )

    assert role == EvidenceRole.EVOLUTION_RESEARCH

    assert (
        source_policy(role).independence_class
        == IndependenceClass.DERIVED
    )


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        (
            "/data/phase22_market_observations.json",
            EvidenceRole.MARKET_OBSERVATION,
        ),
        (
            "/data/phase22_counterfactual_state.json",
            EvidenceRole.COUNTERFACTUAL_EVIDENCE,
        ),
        (
            "/data/simulated_execution_history.jsonl",
            EvidenceRole.EXECUTION_EVIDENCE,
        ),
        (
            "/data/trade_quality_learning_evidence.json",
            EvidenceRole.TRADE_QUALITY_EVIDENCE,
        ),
        (
            "/data/learning_history.json",
            EvidenceRole.LEARNING_EVIDENCE,
        ),
        (
            "/data/phase23_evolution_state.json",
            EvidenceRole.EVOLUTION_RESEARCH,
        ),
        (
            "/data/phase23_evolution_leaderboard.json",
            EvidenceRole.EVOLUTION_RESEARCH,
        ),
        (
            "/data/phase23_strategy_archive.json",
            EvidenceRole.EVOLUTION_RESEARCH,
        ),
        (
            "/data/experiment_history.json",
            EvidenceRole.EXPERIMENT_EVIDENCE,
        ),
        (
            "/data/strategy_proposal_history.json",
            EvidenceRole.EXPERIMENT_EVIDENCE,
        ),
        (
            "/data/champion_challenger_history.json",
            EvidenceRole.EXPERIMENT_EVIDENCE,
        ),
        (
            "/data/champion_config.json",
            EvidenceRole.STRATEGY_METADATA,
        ),
    ],
)
def test_inventory_classification(
    path,
    expected,
):
    assert classify_source_path(path) == expected


def test_current_paper_classification():
    assert classify_source_path(
        "/data/paper_trade_history.json"
    ) == EvidenceRole.PRODUCTION_PAPER_OUTCOME


def test_archived_paper_classification():
    assert classify_source_path(
        "/data/backups/production_paper_epochs/"
        "predecessor/paper_trade_history.json"
    ) == EvidenceRole.HISTORICAL_PAPER_OUTCOME


def test_unknown_source_remains_unknown():
    assert classify_source_path(
        "/data/unrecognized_future_file.xyz"
    ) == EvidenceRole.UNKNOWN

    assert not may_count_as_independent_market_opportunity(
        EvidenceRole.UNKNOWN
    )


def test_provenance_infers_market_role():
    ref = build_provenance_ref(
        source_path=
            "/data/phase22_market_observations.json",
        source_record_locator="observations/4",
    )

    assert (
        ref.source_role
        == EvidenceRole.MARKET_OBSERVATION.value
    )

    assert not ref.derived
    assert not ref.counterfactual


def test_counterfactual_provenance():
    ref = build_provenance_ref(
        source_path=
            "/data/phase22_counterfactual_state.json",
        source_record_locator="records/17",
    )

    assert ref.counterfactual


def test_invalid_sha_rejected():
    with pytest.raises(
        ValueError,
        match="SHA-256",
    ):
        build_provenance_ref(
            source_path=
                "/data/paper_trade_history.json",
            source_sha256="bad",
        )


def test_snapshot_identity_deterministic():
    kwargs = {
        "source_role":
            EvidenceRole.MARKET_OBSERVATION,
        "source_path":
            "/data/phase22_market_observations.json",
        "source_record_locator":
            "observations/4",
        "observed_at":
            T0,
        "token_address":
            TOKEN,
        "payload": {
            "price": 1.25,
            "liquidity": 50000,
        },
    }

    assert (
        build_source_snapshot_id(**kwargs)
        == build_source_snapshot_id(**kwargs)
    )


def test_market_opportunity_provenance():
    provenance = build_provenance_ref(
        source_path=
            "/data/phase22_market_observations.json",
        source_record_locator="observations/4",
    )

    opportunity = build_market_opportunity(
        token_address=TOKEN,
        observed_at=T0,
        features={
            "price": 1.25,
            "liquidity_usd": 50000,
        },
        feature_available_at={
            "price": T0,
            "liquidity_usd": T0,
        },
        provenance=[provenance],
    )

    assert opportunity.opportunity_id.startswith(
        "opp_"
    )

    assert opportunity.correlation_group_id.startswith(
        "corr_"
    )

    assert opportunity.independent_market_observation

    assert len(opportunity.provenance) == 1


def test_future_snapshot_feature_rejected():
    with pytest.raises(
        ValueError,
        match="future feature availability",
    ):
        build_market_opportunity(
            token_address=TOKEN,
            observed_at=
                "2026-10-01T09:03:20Z",
            features={
                "future_price": 99,
            },
            feature_available_at={
                "future_price":
                    "2026-10-01T09:04:20Z",
            },
        )


def test_feature_before_decision_allowed():
    validate_feature_availability(
        decision_at=
            "2026-10-01T09:03:30Z",
        feature_available_at={
            "momentum":
                "2026-10-01T09:03:20Z",
            "liquidity":
                "2026-10-01T09:03:29Z",
        },
    )


def test_future_feature_is_leakage():
    with pytest.raises(
        ValueError,
        match="look-ahead leakage",
    ):
        validate_feature_availability(
            decision_at=
                "2026-10-01T09:03:30Z",
            feature_available_at={
                "future_return":
                    "2026-10-01T09:04:30Z",
            },
        )


@pytest.mark.parametrize(
    "decision",
    [
        "ENTER",
        "WAIT",
        "REJECT",
        "enter",
        "wait",
        "reject",
    ],
)
def test_decision_types(decision):
    opportunity = build_opportunity_id(
        TOKEN,
        T0,
    )

    record = build_strategy_decision(
        opportunity_id=opportunity,
        strategy_id="test_strategy",
        decision=decision,
        decided_at=
            "2026-10-01T09:03:30Z",
    )

    assert record.decision in {
        "ENTER",
        "WAIT",
        "REJECT",
    }

    assert not record.independent_market_observation


def test_invalid_decision_rejected():
    opportunity = build_opportunity_id(
        TOKEN,
        T0,
    )

    with pytest.raises(
        ValueError,
        match="ENTER, WAIT, or REJECT",
    ):
        build_strategy_decision(
            opportunity_id=opportunity,
            strategy_id="test",
            decision="MAYBE",
            decided_at=
                "2026-10-01T09:03:30Z",
        )


def test_decision_future_feature_rejected():
    opportunity = build_opportunity_id(
        TOKEN,
        T0,
    )

    with pytest.raises(
        ValueError,
        match="look-ahead leakage",
    ):
        build_strategy_decision(
            opportunity_id=opportunity,
            strategy_id="test",
            decision="ENTER",
            decided_at=
                "2026-10-01T09:03:30Z",
            feature_available_at={
                "future_outcome":
                    "2026-10-01T09:10:00Z",
            },
        )


def test_realized_outcome_linked():
    opportunity = build_opportunity_id(
        TOKEN,
        T0,
    )

    outcome = build_opportunity_outcome(
        opportunity_id=opportunity,
        outcome_type="paper_trade",
        observed_from=
            "2026-10-01T09:03:30Z",
        observed_until=
            "2026-10-01T09:08:30Z",
        metrics={
            "after_fee_pnl_usd": 4.25,
            "mfe_pct": 8.0,
            "mae_pct": -2.0,
        },
        realized=True,
        counterfactual=False,
    )

    assert outcome.realized
    assert not outcome.counterfactual
    assert not outcome.independent_market_observation


def test_counterfactual_outcome_linked():
    opportunity = build_opportunity_id(
        TOKEN,
        T0,
    )

    outcome = build_opportunity_outcome(
        opportunity_id=opportunity,
        outcome_type=
            "trailing_exit_variant",
        observed_from=
            "2026-10-01T09:03:30Z",
        observed_until=
            "2026-10-01T09:08:30Z",
        metrics={
            "after_fee_pnl_usd": 7.10,
        },
        realized=False,
        counterfactual=True,
    )

    assert outcome.counterfactual
    assert not outcome.independent_market_observation


def test_outcome_cannot_be_both():
    opportunity = build_opportunity_id(
        TOKEN,
        T0,
    )

    with pytest.raises(
        ValueError,
        match="both realized and counterfactual",
    ):
        build_opportunity_outcome(
            opportunity_id=opportunity,
            outcome_type="invalid",
            observed_from=
                "2026-10-01T09:03:30Z",
            observed_until=
                "2026-10-01T09:08:30Z",
            metrics={},
            realized=True,
            counterfactual=True,
        )


def test_outcome_time_order():
    opportunity = build_opportunity_id(
        TOKEN,
        T0,
    )

    with pytest.raises(
        ValueError,
        match="cannot be before",
    ):
        build_opportunity_outcome(
            opportunity_id=opportunity,
            outcome_type="invalid",
            observed_from=
                "2026-10-01T09:08:30Z",
            observed_until=
                "2026-10-01T09:03:30Z",
            metrics={},
            realized=True,
            counterfactual=False,
        )


def test_hash_mapping_order_stable():
    assert stable_hash(
        "test",
        {"a": 1, "b": 2},
    ) == stable_hash(
        "test",
        {"b": 2, "a": 1},
    )


def test_manifest_safety_boundaries():
    rules = contract_manifest()[
        "core_rules"
    ]

    assert rules[
        "one_underlying_opportunity_is_one_independent_observation"
    ]

    assert not rules[
        "strategy_decisions_are_independent_observations"
    ]

    assert not rules[
        "counterfactuals_are_independent_observations"
    ]

    assert not rules[
        "production_promotion_authority"
    ]

    assert not rules[
        "wallet_authority"
    ]

    assert not rules[
        "real_money_execution_authority"
    ]


def test_manifest_serializable():
    json.dumps(
        contract_manifest(),
        sort_keys=True,
    )


def test_records_serializable():
    provenance = build_provenance_ref(
        source_path=
            "/data/phase22_market_observations.json",
        source_record_locator="demo",
    )

    opportunity = build_market_opportunity(
        token_address=TOKEN,
        observed_at=T0,
        features={"score": 80},
        feature_available_at={
            "score": T0,
        },
        provenance=[provenance],
    )

    json.dumps(
        asdict(opportunity),
        sort_keys=True,
    )
