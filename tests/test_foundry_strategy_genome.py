from __future__ import annotations

from dataclasses import replace

import pytest

from python.foundry_strategy_genome import (
    AUTOMATIC_PRODUCTION_PROMOTION_ALLOWED,
    CHAMPION_MUTATION_ALLOWED,
    EXIT_ARCHITECTURES,
    PAPER_HISTORY_MUTATION_ALLOWED,
    REAL_MONEY_EXECUTION_ALLOWED,
    READ_ONLY,
    SEARCH_SPACE_REGISTRY_VERSION,
    STRATEGY_GENOME_VERSION,
    WALLET_AUTHORITY,
    ExitGenome,
    MomentumGenome,
    RegimeExitProfile,
    StrategyGenomeV2,
    assert_valid_genome,
    build_default_genome,
    build_search_space_registry,
    canonical_genome_payload,
    evolve_parameters,
    genome_fingerprint,
    search_space_manifest,
    validate_genome,
)


def test_01_versions():
    assert (
        STRATEGY_GENOME_VERSION
        == "phase24_foundry_strategy_genome_v2"
    )

    assert (
        SEARCH_SPACE_REGISTRY_VERSION
        == "phase24_foundry_search_space_registry_v1"
    )


def test_02_default_genome_valid():
    assert (
        validate_genome(
            build_default_genome()
        )
        == ()
    )


def test_03_complete_sections_present():
    payload = canonical_genome_payload(
        build_default_genome()
    )

    for key in (
        "entry",
        "momentum",
        "liquidity",
        "risk",
        "regime",
        "sizing",
        "exit",
        "portfolio",
        "execution",
    ):
        assert key in payload


def test_04_fingerprint_ignores_strategy_id():
    first = build_default_genome(
        "strategy_A",
        "baseline",
    )

    second = replace(
        first,
        strategy_id="strategy_B",
    )

    assert (
        genome_fingerprint(first)
        == genome_fingerprint(second)
    )


def test_05_fingerprint_changes_with_rules():
    first = build_default_genome()

    second = evolve_parameters(
        first,
        {
            "entry.score_threshold":
                70,
        },
    )

    assert (
        genome_fingerprint(first)
        != genome_fingerprint(second)
    )


def test_06_payload_can_include_strategy_id():
    genome = build_default_genome(
        "abc"
    )

    assert (
        "strategy_id"
        not in canonical_genome_payload(
            genome
        )
    )

    assert (
        canonical_genome_payload(
            genome,
            include_strategy_id=True,
        )["strategy_id"]
        == "abc"
    )


def test_07_registry_paths_unique():
    registry = (
        build_search_space_registry()
    )

    paths = [
        item.path
        for item
        in registry.dimensions
    ]

    assert (
        len(paths)
        == len(
            set(paths)
        )
    )


def test_08_registry_is_broad():
    registry = (
        build_search_space_registry()
    )

    assert (
        len(
            registry.dimensions
        )
        >= 45
    )


def test_09_all_exit_architectures_registered():
    registry = (
        build_search_space_registry()
    )

    assert (
        set(
            EXIT_ARCHITECTURES
        )
        == set(
            registry.exit_architectures
        )
    )

    exit_spec = next(
        item
        for item
        in registry.dimensions
        if (
            item.path
            == "exit.architecture"
        )
    )

    assert (
        set(
            EXIT_ARCHITECTURES
        )
        == set(
            exit_spec.values
        )
    )


@pytest.mark.parametrize(
    "architecture",
    EXIT_ARCHITECTURES,
)
def test_10_every_exit_architecture_representable(
    architecture,
):
    genome = evolve_parameters(
        build_default_genome(),
        {
            "exit.architecture":
                architecture,
        },
    )

    assert (
        genome.exit.architecture
        == architecture
    )

    assert (
        validate_genome(
            genome
        )
        == ()
    )


def test_11_fixed_and_trailing_are_distinct_genomes():
    baseline = (
        build_default_genome()
    )

    fixed = evolve_parameters(
        baseline,
        {
            "exit.architecture":
                "FIXED",
        },
    )

    trailing = evolve_parameters(
        baseline,
        {
            "exit.architecture":
                "TRAILING_PROFIT",
        },
    )

    assert (
        genome_fingerprint(fixed)
        != genome_fingerprint(trailing)
    )


def test_12_hybrid_exit_parameters_representable():
    genome = evolve_parameters(
        build_default_genome(),
        {
            "exit.architecture":
                "HYBRID",

            "exit.fixed_take_profit_pct":
                0.10,

            "exit.fixed_stop_loss_pct":
                0.15,

            "exit.trailing_profit_activation_pct":
                0.075,

            "exit.trailing_profit_distance_pct":
                0.03,

            "exit.break_even_activation_pct":
                0.05,

            "exit.partial_take_profit_pct":
                0.075,

            "exit.partial_exit_fraction":
                0.50,

            "exit.dynamic_tightening":
                True,
        },
    )

    assert (
        genome.exit.architecture
        == "HYBRID"
    )

    assert (
        genome.exit.dynamic_tightening
        is True
    )


def test_13_regime_adaptive_exit_profiles_representable():
    genome = replace(
        build_default_genome(),

        exit=ExitGenome(
            architecture="HYBRID",

            regime_adaptive=True,

            regime_profiles=(
                RegimeExitProfile(
                    regime="TRENDING",

                    take_profit_pct=0.15,

                    trailing_activation_pct=0.05,

                    trailing_distance_pct=0.03,
                ),

                RegimeExitProfile(
                    regime="CHOPPY",

                    take_profit_pct=0.05,

                    stop_loss_pct=0.10,

                    max_hold_minutes=30,
                ),
            ),
        ),
    )

    assert (
        validate_genome(
            genome
        )
        == ()
    )

    assert (
        len(
            genome.exit.regime_profiles
        )
        == 2
    )


def test_14_profiles_require_regime_adaptive():
    genome = replace(
        build_default_genome(),

        exit=ExitGenome(
            regime_adaptive=False,

            regime_profiles=(
                RegimeExitProfile(
                    regime="TRENDING"
                ),
            ),
        ),
    )

    assert (
        "exit.regime_profiles_require_regime_adaptive"
        in validate_genome(
            genome
        )
    )


def test_15_duplicate_regime_profiles_rejected():
    genome = replace(
        build_default_genome(),

        exit=ExitGenome(
            regime_adaptive=True,

            regime_profiles=(
                RegimeExitProfile(
                    regime="TRENDING"
                ),

                RegimeExitProfile(
                    regime="TRENDING"
                ),
            ),
        ),
    )

    assert (
        "exit.duplicate_regime_profile"
        in validate_genome(
            genome
        )
    )


def test_16_momentum_weights_must_sum_to_one():
    genome = replace(
        build_default_genome(),

        momentum=MomentumGenome(
            weight_1m=0.20,
            weight_5m=0.20,
            weight_15m=0.20,
        ),
    )

    assert (
        "momentum.weights_must_sum_to_one"
        in validate_genome(
            genome
        )
    )


def test_17_atomic_momentum_mutation():
    genome = evolve_parameters(
        build_default_genome(),
        {
            "momentum.weight_1m":
                0.20,

            "momentum.weight_5m":
                0.30,

            "momentum.weight_15m":
                0.50,
        },
    )

    assert (
        (
            genome.momentum.weight_1m
            + genome.momentum.weight_5m
            + genome.momentum.weight_15m
        )
        == pytest.approx(
            1.0
        )
    )


def test_18_out_of_registry_value_rejected():
    with pytest.raises(
        ValueError
    ):
        evolve_parameters(
            build_default_genome(),
            {
                "entry.score_threshold":
                    999,
            },
        )


def test_19_unregistered_path_rejected():
    with pytest.raises(
        KeyError
    ):
        evolve_parameters(
            build_default_genome(),
            {
                "production.champion":
                    "forbidden",
            },
        )


def test_20_execution_cost_assumptions_not_evolvable():
    paths = {
        item.path
        for item
        in build_search_space_registry().dimensions
    }

    for path in (
        "execution.fee_rate",
        "execution.network_fee_usd",
        "execution.min_liquidity_usd",
        "execution.max_liquidity_utilization_pct",
    ):
        assert path not in paths


def test_21_execution_assumptions_declared_locked():
    locked = set(
        build_search_space_registry()
        .locked_evaluation_fields
    )

    assert (
        "execution.fee_rate"
        in locked
    )

    assert (
        "execution.network_fee_usd"
        in locked
    )


def test_22_specialist_labs_registered():
    families = set(
        build_search_space_registry()
        .specialist_families
    )

    for family in (
        "momentum",
        "breakout",
        "pullback",
        "liquidity",
        "high_confirmation",
        "regime_adaptive",
        "low_frequency_high_quality",
        "aggressive_momentum",
        "conservative_risk",
        "dynamic_sizing",
        "adaptive_exit",
        "fixed_vs_trailing",
        "hybrid_exit",
        "novelty",
    ):
        assert family in families


def test_23_compute_and_lifetime_contract():
    registry = (
        build_search_space_registry()
    )

    assert (
        registry.active_population_bounded
        is True
    )

    assert (
        registry.lifetime_candidate_count_bounded
        is False
    )


def test_24_registry_has_no_production_authority():
    assert (
        build_search_space_registry()
        .production_authority
        is False
    )


def test_25_position_bounds_enforced():
    baseline = (
        build_default_genome()
    )

    genome = replace(
        baseline,

        sizing=replace(
            baseline.sizing,
            min_position_usd=150,
            max_position_usd=125,
        ),
    )

    assert (
        "sizing.position_bounds_invalid"
        in validate_genome(
            genome
        )
    )


def test_26_liquidity_utilization_enforced():
    baseline = (
        build_default_genome()
    )

    genome = replace(
        baseline,

        sizing=replace(
            baseline.sizing,
            max_liquidity_utilization_pct=1.5,
        ),
    )

    assert (
        "sizing.max_liquidity_utilization_pct_invalid"
        in validate_genome(
            genome
        )
    )


def test_27_partial_exit_fraction_enforced():
    baseline = (
        build_default_genome()
    )

    genome = replace(
        baseline,

        exit=replace(
            baseline.exit,
            partial_exit_fraction=1.5,
        ),
    )

    assert (
        "exit.partial_exit_fraction_invalid"
        in validate_genome(
            genome
        )
    )


def test_28_regime_overlap_rejected():
    baseline = (
        build_default_genome()
    )

    genome = replace(
        baseline,

        regime=replace(
            baseline.regime,

            allowed_regimes=(
                "TRENDING",
                "LOW_LIQUIDITY",
            ),

            blocked_regimes=(
                "LOW_LIQUIDITY",
            ),
        ),
    )

    assert (
        "regime.allowed_blocked_overlap"
        in validate_genome(
            genome
        )
    )


def test_29_assert_valid_genome_raises():
    with pytest.raises(
        ValueError
    ):
        assert_valid_genome(
            StrategyGenomeV2(
                strategy_id="",
                family="",
            )
        )


def test_30_manifest_authority_zero():
    authority = (
        search_space_manifest()[
            "authority"
        ]
    )

    assert authority == {
        "read_only":
            True,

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

        "registry_production_authority":
            False,
    }


def test_31_module_authority_zero():
    assert READ_ONLY is True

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


def test_32_manifest_scale_and_exit_contract():
    manifest = (
        search_space_manifest()
    )

    assert (
        manifest[
            "scale"
        ][
            "active_population_bounded"
        ]
        is True
    )

    assert (
        manifest[
            "scale"
        ][
            "lifetime_candidate_count_bounded"
        ]
        is False
    )

    for architecture in (
        "FIXED",
        "TRAILING_PROFIT",
        "TRAILING_STOP",
        "HYBRID",
        "BREAK_EVEN",
        "PARTIAL",
        "DYNAMIC",
        "MOMENTUM",
        "LIQUIDITY",
        "TIME",
    ):
        assert (
            architecture
            in manifest[
                "exit_architectures"
            ]
        )


def test_33_registry_is_deterministic():
    assert (
        build_search_space_registry()
        == build_search_space_registry()
    )

    assert (
        search_space_manifest()
        == search_space_manifest()
    )


def test_34_all_dimensions_research_only():
    assert all(
        item.research_only
        for item
        in build_search_space_registry()
        .dimensions
    )


def test_35_family_changes_ruleset_identity():
    first = build_default_genome(
        "first",
        "momentum",
    )

    second = build_default_genome(
        "second",
        "pullback",
    )

    assert (
        genome_fingerprint(first)
        != genome_fingerprint(second)
    )


def test_36_negative_regime_exit_rejected():
    genome = replace(
        build_default_genome(),

        exit=ExitGenome(
            regime_adaptive=True,

            regime_profiles=(
                RegimeExitProfile(
                    regime="TRENDING",

                    trailing_distance_pct=-0.01,
                ),
            ),
        ),
    )

    assert (
        "exit.regime_profile."
        "trailing_distance_pct_negative"
        in validate_genome(
            genome
        )
    )


def test_37_locked_fee_cannot_be_mutated():
    with pytest.raises(
        KeyError
    ):
        evolve_parameters(
            build_default_genome(),
            {
                "execution.fee_rate":
                    0.0,
            },
        )


def test_38_exit_search_dimensions_complete():
    paths = {
        item.path
        for item
        in build_search_space_registry()
        .dimensions
    }

    required = {
        "exit.architecture",
        "exit.fixed_stop_loss_pct",
        "exit.fixed_take_profit_pct",
        "exit.trailing_profit_activation_pct",
        "exit.trailing_profit_distance_pct",
        "exit.trailing_stop_activation_pct",
        "exit.trailing_stop_distance_pct",
        "exit.break_even_activation_pct",
        "exit.partial_take_profit_pct",
        "exit.partial_exit_fraction",
        "exit.max_hold_minutes",
        "exit.momentum_exit_threshold",
        "exit.liquidity_deterioration_exit",
        "exit.dynamic_tightening",
        "exit.regime_adaptive",
        "exit.regime_profiles",
    }

    assert (
        required
        <= paths
    )

def test_39_phase24_profitability_genome_has_exactly_60_dimensions():
    registry = build_search_space_registry()
    assert len(registry.dimensions) == 60


def test_40_nine_profitability_dimensions_registered():
    paths = {item.path for item in build_search_space_registry().dimensions}
    assert {
        "entry.min_confirmation_quality",
        "momentum.min_buy_pressure_5m",
        "momentum.min_price_change_5m_pct",
        "momentum.max_price_change_1m_pct",
        "liquidity.min_quality_score",
        "risk.max_risk_score",
        "sizing.min_setup_quality_score",
        "portfolio.max_same_regime_positions",
        "execution.max_expected_round_trip_cost_pct",
        "execution.min_edge_to_cost_ratio",
        "entry.min_volume_velocity_ratio",
        "entry.min_transactions_24h",
        "entry.min_token_age_minutes",
        "entry.max_token_age_minutes",
    } <= paths


def test_41_new_profitability_bounds_are_enforced():
    baseline = build_default_genome()
    invalid = replace(
        baseline,
        risk=replace(baseline.risk, max_risk_score=101.0),
        liquidity=replace(baseline.liquidity, min_quality_score=-1.0),
        execution=replace(baseline.execution, max_expected_round_trip_cost_pct=1.1),
    )
    errors = validate_genome(invalid)
    assert "risk.max_risk_score_out_of_range" in errors
    assert "liquidity.min_quality_score_out_of_range" in errors
    assert "execution.max_expected_round_trip_cost_pct_invalid" in errors


def test_42_edge_to_cost_ratio_must_be_nonnegative():
    baseline = build_default_genome()
    invalid = replace(
        baseline,
        execution=replace(baseline.execution, min_edge_to_cost_ratio=-0.1),
    )
    assert "execution.min_edge_to_cost_ratio_negative" in validate_genome(invalid)


def test_43_activity_and_age_bounds_are_enforced():
    baseline = build_default_genome()
    invalid = replace(
        baseline,
        entry=replace(
            baseline.entry,
            min_volume_velocity_ratio=-0.1,
            min_transactions_24h=-1,
            min_token_age_minutes=60.0,
            max_token_age_minutes=30.0,
        ),
    )
    errors = validate_genome(invalid)
    assert "entry.min_volume_velocity_ratio_negative" in errors
    assert "entry.min_transactions_24h_negative" in errors
    assert "entry.token_age_bounds_invalid" in errors
