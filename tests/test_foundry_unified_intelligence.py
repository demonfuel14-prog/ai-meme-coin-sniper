from __future__ import annotations

from dataclasses import replace

import pytest

from python.foundry_opportunity_reconstruction import (
    CanonicalOpportunity,
    OpportunityBundle,
    ReconstructionResult,
)

from python.foundry_unified_intelligence import (
    AUTOMATIC_PRODUCTION_PROMOTION_ALLOWED,
    CHAMPION_MUTATION_ALLOWED,
    CONTEXT_VERSION,
    FEATURE_LEDGER_SCHEMA_VERSION,
    PAPER_HISTORY_MUTATION_ALLOWED,
    REAL_MONEY_EXECUTION_ALLOWED,
    READ_ONLY,
    SupplementalFeature,
    WALLET_AUTHORITY,
    build_contexts_from_reconstruction,
    build_unified_intelligence_context,
    classify_feature_family,
    context_contract_manifest,
)


def opportunity(
    *,
    features=None,
    availability=None,
    observed_at="2026-10-01T10:00:00Z",
):
    if features is None:
        features = {
            "price":
                1.0,

            "momentum_5m":
                0.10,

            "liquidity_usd":
                50000,

            "confirmation_count":
                4,

            "risk_grade":
                "PASS",

            "market_regime":
                "TRENDING",

            "score":
                75,
        }

    features = dict(
        features
    )

    if availability is None:
        availability = {
            key:
                observed_at
            for key
            in features
        }

    availability = dict(
        availability
    )

    return CanonicalOpportunity(
        opportunity_id=(
            "opportunity_A"
        ),

        correlation_group_id=(
            "correlation_A"
        ),

        token_address=(
            "TokenA"
        ),

        observed_at=(
            observed_at
        ),

        anchor_evidence_id=(
            "evidence_anchor"
        ),

        market_evidence_ids=(
            "evidence_anchor",
            "evidence_market_2",
        ),

        source_paths=(
            "phase22_market_observations.json",
        ),

        features=(
            features
        ),

        feature_available_at=(
            availability
        ),

        independent_sample_contribution=1,
    )


def bundle(
    item,
):
    return OpportunityBundle(
        opportunity=item,

        correlated_evidence_ids=(
            "fixed_outcome",
            "trailing_outcome",
            "execution_1",
        ),

        realized_outcome_evidence_ids=(),

        counterfactual_evidence_ids=(
            "fixed_outcome",
            "trailing_outcome",
        ),

        execution_evidence_ids=(
            "execution_1",
        ),

        derived_research_evidence_ids=(),

        context_evidence_ids=(),
    )


def test_01_versioned_contract():
    assert (
        CONTEXT_VERSION
        == "phase24_foundry_unified_intelligence_context_v1"
    )

    assert (
        FEATURE_LEDGER_SCHEMA_VERSION
        == "phase24_foundry_feature_availability_ledger_v1"
    )


@pytest.mark.parametrize(
    (
        "key",
        "family",
    ),
    [
        (
            "price",
            "market",
        ),
        (
            "momentum_5m",
            "momentum",
        ),
        (
            "momentum_15m",
            "momentum",
        ),
        (
            "liquidity_usd",
            "liquidity",
        ),
        (
            "volume_24h_usd",
            "liquidity",
        ),
        (
            "buy_sell_ratio",
            "liquidity",
        ),
        (
            "breakout_confirmed",
            "confirmation",
        ),
        (
            "buying_pressure",
            "confirmation",
        ),
        (
            "risk_grade",
            "risk",
        ),
        (
            "token_age_minutes",
            "risk",
        ),
        (
            "market_regime",
            "regime",
        ),
        (
            "volatility",
            "regime",
        ),
        (
            "entry_slippage_pct",
            "execution",
        ),
        (
            "execution_fee_usd",
            "execution",
        ),
        (
            "score",
            "setup_quality",
        ),
        (
            "setup_quality",
            "setup_quality",
        ),
    ],
)
def test_02_feature_family_classifier(
    key,
    family,
):
    assert (
        classify_feature_family(
            key
        )
        == family
    )


def test_03_context_exposes_available_market_features():
    context = (
        build_unified_intelligence_context(
            opportunity()
        )
    )

    assert (
        context.decision_features[
            "price"
        ]
        == 1.0
    )

    assert (
        context.decision_features[
            "momentum_5m"
        ]
        == 0.10
    )

    assert (
        context.decision_features[
            "liquidity_usd"
        ]
        == 50000
    )

    assert (
        context.usable_feature_count
        == 7
    )

    assert (
        context.blocked_feature_count
        == 0
    )


def test_04_feature_ledger_preserves_provenance():
    context = (
        build_unified_intelligence_context(
            opportunity()
        )
    )

    entry = next(
        item
        for item
        in context.feature_ledger
        if (
            item.feature_key
            == "price"
        )
    )

    assert (
        entry.source_evidence_ids
        == (
            "evidence_anchor",
            "evidence_market_2",
        )
    )

    assert (
        entry.source_paths
        == (
            "phase22_market_observations.json",
        )
    )


def test_05_future_feature_is_blocked():
    item = opportunity(
        features={
            "price":
                1.0,

            "momentum_5m":
                0.2,
        },

        availability={
            "price":
                "2026-10-01T10:00:00Z",

            "momentum_5m":
                "2026-10-01T10:01:00Z",
        },
    )

    context = (
        build_unified_intelligence_context(
            item,

            decision_at=(
                "2026-10-01T10:00:30Z"
            ),
        )
    )

    assert (
        context.decision_features
        == {
            "price":
                1.0,
        }
    )

    assert (
        context.blocked_feature_count
        == 1
    )

    blocked = next(
        entry
        for entry
        in context.feature_ledger
        if (
            entry.feature_key
            == "momentum_5m"
        )
    )

    assert (
        blocked.eligible_at_decision
        is False
    )

    assert (
        blocked.block_reason
        == "feature_available_after_decision"
    )

    assert (
        blocked.to_dict()["value"]
        is None
    )


def test_06_future_feature_value_not_exposed():
    secret_future_value = 999999

    item = opportunity(
        features={
            "future_signal":
                secret_future_value,
        },

        availability={
            "future_signal":
                "2026-10-01T10:05:00Z",
        },
    )

    context = (
        build_unified_intelligence_context(
            item,

            decision_at=(
                "2026-10-01T10:00:00Z"
            ),
        )
    )

    serialized = (
        context.to_dict()
    )

    assert (
        "future_signal"
        not in serialized[
            "decision_features"
        ]
    )

    assert (
        serialized[
            "feature_ledger"
        ][0]["value"]
        is None
    )


def test_07_missing_availability_time_is_blocked():
    item = opportunity(
        features={
            "price":
                1.0,
        },

        availability={},
    )

    context = (
        build_unified_intelligence_context(
            item
        )
    )

    entry = (
        context.feature_ledger[0]
    )

    assert (
        entry.eligible_at_decision
        is False
    )

    assert (
        entry.block_reason
        == "missing_feature_availability_time"
    )

    assert (
        context.decision_features
        == {}
    )


def test_08_invalid_availability_time_is_blocked():
    item = opportunity(
        features={
            "price":
                1.0,
        },

        availability={
            "price":
                "not-a-time",
        },
    )

    context = (
        build_unified_intelligence_context(
            item
        )
    )

    entry = (
        context.feature_ledger[0]
    )

    assert (
        entry.eligible_at_decision
        is False
    )

    assert (
        entry.block_reason
        == "invalid_feature_availability_time"
    )


def test_09_decision_cannot_precede_opportunity():
    with pytest.raises(
        ValueError
    ):
        build_unified_intelligence_context(
            opportunity(),

            decision_at=(
                "2026-10-01T09:59:59Z"
            ),
        )


def test_10_explicit_null_is_preserved():
    item = opportunity(
        features={
            "momentum_5m":
                None,
        },

        availability={
            "momentum_5m":
                "2026-10-01T10:00:00Z",
        },
    )

    context = (
        build_unified_intelligence_context(
            item
        )
    )

    entry = (
        context.feature_ledger[0]
    )

    assert (
        entry.value_state
        == "EXPLICIT_NULL"
    )

    assert (
        entry.eligible_at_decision
        is True
    )

    assert (
        "momentum_5m"
        in context.decision_features
    )

    assert (
        context.decision_features[
            "momentum_5m"
        ]
        is None
    )

    assert (
        context.usable_feature_count
        == 0
    )


def test_11_missing_required_feature_is_explicit():
    context = (
        build_unified_intelligence_context(
            opportunity(),

            required_features=(
                "price",
                "not_observed",
            ),
        )
    )

    assert (
        context.missing_required_features
        == (
            "not_observed",
        )
    )


def test_12_explicit_null_required_feature_is_missing():
    item = opportunity(
        features={
            "risk_grade":
                None,
        },

        availability={
            "risk_grade":
                "2026-10-01T10:00:00Z",
        },
    )

    context = (
        build_unified_intelligence_context(
            item,

            required_features=(
                "risk_grade",
            ),
        )
    )

    assert (
        context.missing_required_features
        == (
            "risk_grade",
        )
    )


def test_13_future_required_feature_is_blocked_not_missing():
    item = opportunity(
        features={
            "risk_grade":
                "PASS",
        },

        availability={
            "risk_grade":
                "2026-10-01T10:05:00Z",
        },
    )

    context = (
        build_unified_intelligence_context(
            item,

            decision_at=(
                "2026-10-01T10:00:00Z"
            ),

            required_features=(
                "risk_grade",
            ),
        )
    )

    assert (
        context.missing_required_features
        == ()
    )

    assert (
        context.blocked_required_features
        == (
            "risk_grade",
        )
    )


def test_14_input_order_does_not_change_context_identity():
    first = opportunity(
        features={
            "price":
                1.0,

            "score":
                70,
        },

        availability={
            "price":
                "2026-10-01T10:00:00Z",

            "score":
                "2026-10-01T10:00:00Z",
        },
    )

    second = opportunity(
        features={
            "score":
                70,

            "price":
                1.0,
        },

        availability={
            "score":
                "2026-10-01T10:00:00Z",

            "price":
                "2026-10-01T10:00:00Z",
        },
    )

    a = (
        build_unified_intelligence_context(
            first,

            required_features=(
                "score",
                "price",
            ),
        )
    )

    b = (
        build_unified_intelligence_context(
            second,

            required_features=(
                "price",
                "score",
            ),
        )
    )

    assert (
        a.context_id
        == b.context_id
    )

    assert (
        a.feature_ledger
        == b.feature_ledger
    )


def test_15_context_identity_changes_with_decision_time():
    item = opportunity()

    first = (
        build_unified_intelligence_context(
            item,

            decision_at=(
                "2026-10-01T10:00:00Z"
            ),
        )
    )

    second = (
        build_unified_intelligence_context(
            item,

            decision_at=(
                "2026-10-01T10:00:01Z"
            ),
        )
    )

    assert (
        first.context_id
        != second.context_id
    )


def test_16_correlated_outcomes_are_references_not_features():
    item = opportunity()

    context = (
        build_unified_intelligence_context(
            item,
            bundle=bundle(
                item
            ),
        )
    )

    assert (
        context.counterfactual_evidence_ids
        == (
            "fixed_outcome",
            "trailing_outcome",
        )
    )

    assert (
        context.execution_evidence_ids
        == (
            "execution_1",
        )
    )

    assert (
        "fixed_outcome"
        not in context.decision_features
    )

    assert (
        "trailing_outcome"
        not in context.decision_features
    )

    assert (
        "execution_1"
        not in context.decision_features
    )


def test_17_fixed_and_trailing_outcomes_do_not_change_context_id():
    item = opportunity()

    without = (
        build_unified_intelligence_context(
            item
        )
    )

    with_outcomes = (
        build_unified_intelligence_context(
            item,
            bundle=bundle(
                item
            ),
        )
    )

    assert (
        without.context_id
        == with_outcomes.context_id
    )

    assert (
        without.decision_features
        == with_outcomes.decision_features
    )


def test_18_wrong_bundle_is_rejected():
    item = opportunity()

    other = replace(
        item,
        opportunity_id=(
            "opportunity_B"
        ),
    )

    with pytest.raises(
        ValueError
    ):
        build_unified_intelligence_context(
            item,
            bundle=bundle(
                other
            ),
        )


def test_19_contexts_from_reconstruction_one_per_opportunity():
    first = opportunity()

    second = replace(
        first,

        opportunity_id=(
            "opportunity_B"
        ),

        correlation_group_id=(
            "correlation_B"
        ),

        token_address=(
            "TokenB"
        ),

        observed_at=(
            "2026-10-01T10:01:00Z"
        ),

        feature_available_at={
            key:
                "2026-10-01T10:01:00Z"
            for key
            in first.features
        },
    )

    result = ReconstructionResult(
        opportunities=(
            second,
            first,
        ),

        links=(),

        unresolved=(),

        bundles=(
            bundle(
                first
            ),

            bundle(
                second
            ),
        ),
    )

    contexts = (
        build_contexts_from_reconstruction(
            result
        )
    )

    assert (
        len(contexts)
        == 2
    )

    assert (
        [
            item.token_address
            for item
            in contexts
        ]
        == [
            "TokenA",
            "TokenB",
        ]
    )


def test_20_context_preserves_correlation_identity():
    item = opportunity()

    context = (
        build_unified_intelligence_context(
            item
        )
    )

    assert (
        context.opportunity_id
        == "opportunity_A"
    )

    assert (
        context.correlation_group_id
        == "correlation_A"
    )


def test_21_family_index_contains_feature_keys():
    context = (
        build_unified_intelligence_context(
            opportunity()
        )
    )

    assert (
        "momentum_5m"
        in context.feature_families[
            "momentum"
        ]
    )

    assert (
        "liquidity_usd"
        in context.feature_families[
            "liquidity"
        ]
    )

    assert (
        "risk_grade"
        in context.feature_families[
            "risk"
        ]
    )

    assert (
        "market_regime"
        in context.feature_families[
            "regime"
        ]
    )

    assert (
        "score"
        in context.feature_families[
            "setup_quality"
        ]
    )


def test_22_timezone_equivalence_is_canonical():
    item = opportunity()

    a = (
        build_unified_intelligence_context(
            item,

            decision_at=(
                "2026-10-01T10:00:00Z"
            ),
        )
    )

    b = (
        build_unified_intelligence_context(
            item,

            decision_at=(
                "2026-10-01T05:00:00-05:00"
            ),
        )
    )

    assert (
        a.context_id
        == b.context_id
    )

    assert (
        a.decision_at
        == b.decision_at
    )


def test_23_naive_decision_timestamp_rejected():
    with pytest.raises(
        ValueError
    ):
        build_unified_intelligence_context(
            opportunity(),

            decision_at=(
                "2026-10-01T10:00:00"
            ),
        )


def test_24_nested_feature_value_is_deterministic():
    item = opportunity(
        features={
            "market_snapshot": {
                "b":
                    2,

                "a":
                    1,
            },
        },

        availability={
            "market_snapshot":
                "2026-10-01T10:00:00Z",
        },
    )

    first = (
        build_unified_intelligence_context(
            item
        )
    )

    second = (
        build_unified_intelligence_context(
            replace(
                item,

                features={
                    "market_snapshot": {
                        "a":
                            1,

                        "b":
                            2,
                    },
                },
            )
        )
    )

    assert (
        first.context_id
        == second.context_id
    )


def test_25_supplemental_decision_feature_is_usable():
    context = (
        build_unified_intelligence_context(
            opportunity(),

            supplemental_features=(
                SupplementalFeature(
                    feature_key=(
                        "mtf_momentum_score"
                    ),

                    value=(
                        0.82
                    ),

                    available_at=(
                        "2026-10-01T10:00:00Z"
                    ),

                    family=(
                        "momentum"
                    ),

                    source_evidence_ids=(
                        "mtf_evidence",
                    ),

                    source_paths=(
                        "multi_timeframe_momentum.py",
                    ),

                    evidence_role=(
                        "decision_context"
                    ),
                ),
            ),
        )
    )

    assert (
        context.decision_features[
            "mtf_momentum_score"
        ]
        == 0.82
    )

    entry = next(
        item
        for item
        in context.feature_ledger
        if (
            item.feature_key
            == "mtf_momentum_score"
        )
    )

    assert (
        entry.family
        == "momentum"
    )

    assert (
        entry.source_evidence_ids
        == (
            "mtf_evidence",
        )
    )


def test_26_future_supplemental_feature_is_blocked():
    context = (
        build_unified_intelligence_context(
            opportunity(),

            decision_at=(
                "2026-10-01T10:00:00Z"
            ),

            supplemental_features=(
                SupplementalFeature(
                    feature_key=(
                        "regime_after_decision"
                    ),

                    value=(
                        "TRENDING"
                    ),

                    available_at=(
                        "2026-10-01T10:00:01Z"
                    ),

                    family=(
                        "regime"
                    ),
                ),
            ),
        )
    )

    assert (
        "regime_after_decision"
        not in context.decision_features
    )

    entry = next(
        item
        for item
        in context.feature_ledger
        if (
            item.feature_key
            == "regime_after_decision"
        )
    )

    assert (
        entry.eligible_at_decision
        is False
    )

    assert (
        entry.block_reason
        == "feature_available_after_decision"
    )


@pytest.mark.parametrize(
    "role",
    [
        "realized_outcome",
        "counterfactual",
        "execution_outcome",
        "derived_research_outcome",
    ],
)
def test_27_outcome_role_cannot_be_injected_as_feature(
    role,
):
    with pytest.raises(
        ValueError
    ):
        build_unified_intelligence_context(
            opportunity(),

            supplemental_features=(
                SupplementalFeature(
                    feature_key=(
                        f"forbidden_{role}"
                    ),

                    value=(
                        123
                    ),

                    available_at=(
                        "2026-10-01T10:00:00Z"
                    ),

                    evidence_role=(
                        role
                    ),
                ),
            ),
        )


def test_28_duplicate_feature_key_is_rejected():
    with pytest.raises(
        ValueError
    ):
        build_unified_intelligence_context(
            opportunity(),

            supplemental_features=(
                SupplementalFeature(
                    feature_key=(
                        "price"
                    ),

                    value=(
                        999
                    ),

                    available_at=(
                        "2026-10-01T10:00:00Z"
                    ),
                ),
            ),
        )


def test_29_contract_manifest_blocks_leakage():
    rules = (
        context_contract_manifest()[
            "rules"
        ]
    )

    assert (
        rules[
            "missing_features_are_not_invented"
        ]
        is True
    )

    assert (
        rules[
            "every_feature_requires_availability_time"
        ]
        is True
    )

    assert (
        rules[
            "future_features_are_blocked"
        ]
        is True
    )

    assert (
        rules[
            "outcomes_are_decision_features"
        ]
        is False
    )

    assert (
        rules[
            "counterfactuals_are_decision_features"
        ]
        is False
    )

    assert (
        rules[
            "correlated_evidence_is_reference_only"
        ]
        is True
    )

    assert (
        rules[
            "outcome_roles_cannot_be_injected_as_features"
        ]
        is True
    )

    assert (
        rules[
            "fixed_and_trailing_outcomes_do_not_change_context"
        ]
        is True
    )


def test_30_zero_production_authority():
    assert (
        READ_ONLY
        is True
    )

    assert (
        AUTOMATIC_PRODUCTION_PROMOTION_ALLOWED
        is False
    )

    assert (
        CHAMPION_MUTATION_ALLOWED
        is False
    )

    assert (
        PAPER_HISTORY_MUTATION_ALLOWED
        is False
    )

    assert (
        WALLET_AUTHORITY
        is False
    )

    assert (
        REAL_MONEY_EXECUTION_ALLOWED
        is False
    )


def test_31_manifest_zero_production_authority():
    rules = (
        context_contract_manifest()[
            "rules"
        ]
    )

    assert (
        rules[
            "production_promotion_authority"
        ]
        is False
    )

    assert (
        rules[
            "champion_mutation_authority"
        ]
        is False
    )

    assert (
        rules[
            "paper_history_mutation_authority"
        ]
        is False
    )

    assert (
        rules[
            "wallet_authority"
        ]
        is False
    )

    assert (
        rules[
            "real_money_execution_authority"
        ]
        is False
    )


def test_32_serialization_reports_feature_counts():
    context = (
        build_unified_intelligence_context(
            opportunity()
        )
    )

    payload = (
        context.to_dict()
    )

    assert (
        payload[
            "usable_feature_count"
        ]
        == 7
    )

    assert (
        payload[
            "blocked_feature_count"
        ]
        == 0
    )

    assert (
        payload[
            "context_version"
        ]
        == CONTEXT_VERSION
    )