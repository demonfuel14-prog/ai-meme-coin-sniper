from __future__ import annotations

from dataclasses import replace

import pytest

from python.foundry_research_swarm import (
    DEFAULT_ACTIVE_POPULATION,
    FAMILY_ORDER,
    MAX_ACTIVE_POPULATION,
    build_default_island_specs,
    build_research_swarm,
    candidate_counts_by_island,
    candidates_for_family,
    diversity_summary,
    exit_architecture_counts,
    swarm_manifest,
    validate_research_swarm,
)

from python.foundry_strategy_genome import (
    EXIT_ARCHITECTURES,
    genome_fingerprint,
    validate_genome,
)


def test_default_population():
    assert (
        DEFAULT_ACTIVE_POPULATION
        == 240
    )


def test_active_compute_ceiling():
    assert (
        MAX_ACTIVE_POPULATION
        == 512
    )


def test_fifteen_specialist_islands():
    specs = (
        build_default_island_specs()
    )

    assert len(specs) == 15

    assert (
        tuple(
            item.family
            for item
            in specs
        )
        == FAMILY_ORDER
    )


def test_default_population_is_16_per_island():
    specs = (
        build_default_island_specs()
    )

    assert all(
        item.target_population == 16
        for item
        in specs
    )

    assert (
        sum(
            item.target_population
            for item
            in specs
        )
        == 240
    )


def test_population_below_island_count_rejected():
    with pytest.raises(
        ValueError
    ):
        build_default_island_specs(
            14
        )


def test_population_above_compute_ceiling_rejected():
    with pytest.raises(
        ValueError
    ):
        build_default_island_specs(
            513
        )


def test_default_swarm_has_240_candidates():
    plan = build_research_swarm()

    assert (
        len(
            plan.candidates
        )
        == 240
    )


def test_default_swarm_valid():
    plan = build_research_swarm()

    assert (
        validate_research_swarm(
            plan
        )
        == ()
    )


def test_candidate_ids_unique():
    plan = build_research_swarm()

    values = [
        item.candidate_id
        for item
        in plan.candidates
    ]

    assert (
        len(
            values
        )
        == len(
            set(
                values
            )
        )
    )


def test_ruleset_fingerprints_unique():
    plan = build_research_swarm()

    values = [
        item.genome_fingerprint
        for item
        in plan.candidates
    ]

    assert (
        len(
            values
        )
        == len(
            set(
                values
            )
        )
    )


def test_all_candidate_genomes_valid():
    plan = build_research_swarm()

    assert all(
        validate_genome(
            item.genome
        )
        == ()
        for item
        in plan.candidates
    )


def test_candidate_fingerprint_matches_genome():
    plan = build_research_swarm()

    assert all(
        item.genome_fingerprint
        == genome_fingerprint(
            item.genome
        )
        for item
        in plan.candidates
    )


def test_all_candidates_research_only():
    plan = build_research_swarm()

    assert all(
        item.research_only
        is True
        for item
        in plan.candidates
    )

    assert all(
        item.production_authority
        is False
        for item
        in plan.candidates
    )


def test_island_counts_match_targets():
    plan = build_research_swarm()

    counts = (
        candidate_counts_by_island(
            plan
        )
    )

    for island in plan.islands:
        assert (
            counts[
                island.island_id
            ]
            == island.target_population
        )


def test_population_is_deterministic():
    first = build_research_swarm(
        generation=0
    )

    second = build_research_swarm(
        generation=0
    )

    assert first == second


def test_next_generation_changes_candidate_identity():
    first = build_research_swarm(
        generation=0
    )

    second = build_research_swarm(
        generation=1
    )

    first_ids = {
        item.candidate_id
        for item
        in first.candidates
    }

    second_ids = {
        item.candidate_id
        for item
        in second.candidates
    }

    assert first_ids.isdisjoint(
        second_ids
    )


def test_all_exit_architectures_present():
    counts = (
        exit_architecture_counts(
            build_research_swarm()
        )
    )

    assert (
        {
            key
            for key, value
            in counts.items()
            if value > 0
        }
        == set(
            EXIT_ARCHITECTURES
        )
    )


def test_fixed_vs_trailing_island():
    candidates = (
        candidates_for_family(
            build_research_swarm(),
            "fixed_vs_trailing",
        )
    )

    architectures = {
        item.genome.exit.architecture
        for item
        in candidates
    }

    assert architectures == {
        "FIXED",
        "TRAILING_PROFIT",
        "TRAILING_STOP",
        "HYBRID",
    }


def test_hybrid_island():
    candidates = (
        candidates_for_family(
            build_research_swarm(),
            "hybrid_exit",
        )
    )

    assert all(
        item.genome.exit.architecture
        == "HYBRID"
        for item
        in candidates
    )


def test_breakout_island():
    candidates = (
        candidates_for_family(
            build_research_swarm(),
            "breakout",
        )
    )

    assert all(
        item.genome.entry.require_breakout
        is True
        for item
        in candidates
    )

    assert all(
        item.genome.entry.allow_pullback
        is False
        for item
        in candidates
    )


def test_pullback_island():
    candidates = (
        candidates_for_family(
            build_research_swarm(),
            "pullback",
        )
    )

    assert all(
        item.genome.entry.require_breakout
        is False
        for item
        in candidates
    )

    assert all(
        item.genome.entry.allow_pullback
        is True
        for item
        in candidates
    )


def test_high_confirmation_island():
    candidates = (
        candidates_for_family(
            build_research_swarm(),
            "high_confirmation",
        )
    )

    assert all(
        item.genome.entry.min_confirmations
        >= 4
        for item
        in candidates
    )


def test_low_frequency_high_quality_island():
    candidates = (
        candidates_for_family(
            build_research_swarm(),
            "low_frequency_high_quality",
        )
    )

    assert all(
        item.genome.entry.score_threshold
        >= 75
        for item
        in candidates
    )


def test_conservative_risk_island():
    candidates = (
        candidates_for_family(
            build_research_swarm(),
            "conservative_risk",
        )
    )

    assert all(
        item.genome.risk.allowed_grades
        == (
            "PASS",
        )
        for item
        in candidates
    )

    assert all(
        item.genome.risk.missing_data_behavior
        == "REJECT"
        for item
        in candidates
    )


def test_diversity_summary():
    summary = (
        diversity_summary(
            build_research_swarm()
        )
    )

    assert (
        summary["candidate_count"]
        == 240
    )

    assert (
        summary["unique_rulesets"]
        == 240
    )

    assert (
        summary["duplicate_rulesets"]
        == 0
    )

    assert (
        summary[
            "specialist_family_count"
        ]
        == 15
    )

    assert (
        summary[
            "exit_architecture_count"
        ]
        == 10
    )


def test_production_authority_disabled():
    manifest = swarm_manifest()

    authority = manifest[
        "authority"
    ]

    assert authority == {
        "automatic_production_promotion":
            False,

        "champion_mutation":
            False,

        "paper_history_mutation":
            False,

        "wallet_authority":
            False,

        "real_money_execution":
            False,
    }


def test_scale_contract():
    scale = swarm_manifest()[
        "scale"
    ]

    assert (
        scale[
            "active_compute_bounded"
        ]
        is True
    )

    assert (
        scale[
            "lifetime_research_bounded"
        ]
        is False
    )

    assert (
        scale[
            "realistic_execution_required"
        ]
        is True
    )


def test_candidate_generation_not_independent_evidence():
    rules = swarm_manifest()[
        "scientific_rules"
    ]

    assert (
        rules[
            "candidate_generation_does_not_create_independent_market_evidence"
        ]
        is True
    )


def test_corrupt_production_authority_detected():
    plan = build_research_swarm(
        target_active_population=15
    )

    corrupt = replace(
        plan,
        automatic_production_promotion=True,
    )

    assert (
        "automatic_production_promotion_forbidden"
        in validate_research_swarm(
            corrupt
        )
    )


def test_small_live_swarm_keeps_multiple_evidence_compatible_candidates():
    plan = build_research_swarm(generation=0, target_active_population=20)
    compatible = [
        candidate
        for candidate in plan.candidates
        if candidate.genome.entry.min_confirmations == 0
        and candidate.genome.entry.require_breakout is False
        and candidate.genome.momentum.require_acceleration is False
        and candidate.genome.liquidity.require_stability is False
    ]

    assert len(compatible) >= 4
    assert len({item.genome_fingerprint for item in compatible}) == len(compatible)


def test_specialist_overrides_do_not_starve_evidence_compatible_cohort():
    plan = build_research_swarm(generation=0, target_active_population=20)
    compatible = [
        candidate
        for candidate in plan.candidates
        if candidate.ordinal % 3 == 0
    ]

    assert len(compatible) >= 6
    assert len({item.family for item in compatible}) >= 5
    assert len({item.genome_fingerprint for item in compatible}) == len(compatible)

    for candidate in compatible:
        assert candidate.genome.entry.min_confirmations == 0
        assert candidate.genome.entry.require_breakout is False
        assert candidate.genome.momentum.require_acceleration is False
        assert candidate.genome.liquidity.require_stability is False
        assert candidate.genome.liquidity.reject_deteriorating is False
