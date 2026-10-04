from __future__ import annotations

from dataclasses import (
    dataclass,
    replace,
)

from typing import Any

from python.foundry_strategy_genome import (
    EXIT_ARCHITECTURES,
    StrategyGenomeV2,
    assert_valid_genome,
    build_default_genome,
    build_search_space_registry,
    evolve_parameters,
    genome_fingerprint,
    validate_genome,
)


RESEARCH_SWARM_VERSION = (
    "phase24_foundry_research_swarm_v1"
)

ISLAND_REGISTRY_VERSION = (
    "phase24_foundry_specialist_islands_v1"
)

DEFAULT_ACTIVE_POPULATION = 240

MAX_ACTIVE_POPULATION = 512

# Advance generations through the search lattice without jumping every
# dimension by a full 512-slot population.  The old 512 stride made small
# 20-member live swarms land on the same restrictive buy-pressure band,
# starving entire generations of executable candidates.
GENERATION_SEARCH_STRIDE = 37

ACTIVE_COMPUTE_BOUNDED = True

LIFETIME_RESEARCH_BOUNDED = False

SIMULATED_RESEARCH_ONLY = True

REALISTIC_EXECUTION_REQUIRED = True

AUTOMATIC_PRODUCTION_PROMOTION_ALLOWED = False

CHAMPION_MUTATION_ALLOWED = False

PAPER_HISTORY_MUTATION_ALLOWED = False

WALLET_AUTHORITY = False

REAL_MONEY_EXECUTION_ALLOWED = False


FAMILY_ORDER = (
    "baseline",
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
)


FAMILY_FOCUS = {
    "baseline": (
        "broad_parameter_search",
    ),

    "momentum": (
        "momentum",
        "entry",
    ),

    "breakout": (
        "breakout_entry",
        "confirmation",
    ),

    "pullback": (
        "pullback_entry",
        "confirmation",
    ),

    "liquidity": (
        "liquidity_quality",
        "execution_capacity",
    ),

    "high_confirmation": (
        "entry_confirmation",
        "selectivity",
    ),

    "regime_adaptive": (
        "market_regime",
        "conditional_behavior",
    ),

    "low_frequency_high_quality": (
        "selectivity",
        "setup_quality",
    ),

    "aggressive_momentum": (
        "momentum",
        "fast_entry",
    ),

    "conservative_risk": (
        "risk",
        "drawdown_control",
    ),

    "dynamic_sizing": (
        "position_sizing",
        "liquidity_adjustment",
        "risk_adjustment",
    ),

    "adaptive_exit": (
        "exit_architecture",
        "dynamic_management",
    ),

    "fixed_vs_trailing": (
        "fixed_exit",
        "trailing_exit",
        "controlled_exit_comparison",
    ),

    "hybrid_exit": (
        "hybrid_exit",
        "partial_exit",
        "break_even",
    ),

    "novelty": (
        "diversity",
        "novel_combinations",
    ),
}


SCORE_THRESHOLDS = (
    40,
    45,
    50,
    55,
    60,
    65,
    70,
    75,
    80,
    85,
    90,
)

CONFIRMATION_COUNTS = (
    0,
    1,
    2,
    3,
    4,
    5,
    6,
)

BUY_PRESSURES = (
    0.45,
    0.50,
    0.55,
    0.60,
    0.65,
    0.70,
    0.75,
    0.80,
)

STOP_LOSSES = (
    0.05,
    0.075,
    0.10,
    0.125,
    0.15,
    0.20,
    0.25,
)

TAKE_PROFITS = (
    0.025,
    0.05,
    0.075,
    0.10,
    0.15,
    0.20,
    0.30,
)

POSITION_SIZES = (
    25.0,
    50.0,
    75.0,
    100.0,
    125.0,
)

HOLD_MINUTES = (
    5,
    10,
    15,
    30,
    60,
    120,
    240,
    480,
)

TRAILING_ACTIVATIONS = (
    0.025,
    0.05,
    0.075,
    0.10,
    0.15,
)

TRAILING_DISTANCES = (
    0.01,
    0.02,
    0.03,
    0.05,
    0.075,
)


@dataclass(
    frozen=True
)
class IslandSpec:
    island_id: str
    family: str
    target_population: int

    objectives: tuple[
        str,
        ...,
    ]

    mutation_focus: tuple[
        str,
        ...,
    ]

    preserve_diversity: bool = True

    production_authority: bool = False


@dataclass(
    frozen=True
)
class ResearchCandidate:
    candidate_id: str

    island_id: str
    family: str

    generation: int
    slot: int
    ordinal: int

    seed_parent_fingerprint: str
    genome_fingerprint: str

    genome: StrategyGenomeV2

    research_only: bool = True

    production_authority: bool = False


@dataclass(
    frozen=True
)
class ResearchSwarmPlan:
    swarm_version: str

    island_registry_version: str

    generation: int

    target_active_population: int

    islands: tuple[
        IslandSpec,
        ...,
    ]

    candidates: tuple[
        ResearchCandidate,
        ...,
    ]

    simulated_research_capital_mode: str

    active_compute_bounded: bool

    lifetime_research_bounded: bool

    realistic_execution_required: bool

    automatic_production_promotion: bool

    champion_mutation_authority: bool

    wallet_authority: bool

    real_money_execution_authority: bool


def _pick(
    values: tuple[Any, ...],
    index: int,
) -> Any:
    return values[
        index
        % len(values)
    ]


def _mixed_radix_value(
    ordinal: int,
    values: tuple[Any, ...],
    divisor: int,
) -> Any:
    return values[
        (
            ordinal
            // divisor
        )
        % len(values)
    ]


def build_default_island_specs(
    target_active_population: int = (
        DEFAULT_ACTIVE_POPULATION
    ),
) -> tuple[
    IslandSpec,
    ...,
]:
    registry = (
        build_search_space_registry()
    )

    if (
        tuple(
            registry.specialist_families
        )
        != FAMILY_ORDER
    ):
        raise ValueError(
            "Step 6 specialist-family registry "
            "does not match Step 7."
        )

    if (
        target_active_population
        < len(
            FAMILY_ORDER
        )
    ):
        raise ValueError(
            "Active population must provide "
            "at least one candidate per island."
        )

    if (
        target_active_population
        > MAX_ACTIVE_POPULATION
    ):
        raise ValueError(
            "Requested population exceeds "
            "bounded active-compute ceiling."
        )

    base = (
        target_active_population
        // len(
            FAMILY_ORDER
        )
    )

    remainder = (
        target_active_population
        % len(
            FAMILY_ORDER
        )
    )

    specs: list[
        IslandSpec
    ] = []

    for index, family in enumerate(
        FAMILY_ORDER
    ):
        population = (
            base
            + (
                1
                if index < remainder
                else 0
            )
        )

        specs.append(
            IslandSpec(
                island_id=(
                    "island_"
                    + family
                ),

                family=family,

                target_population=(
                    population
                ),

                objectives=(
                    "after_fee_expectancy",
                    "profit_factor",
                    "drawdown_control",
                    "period_consistency",
                    "walk_forward_robustness",
                    "execution_robustness",
                ),

                mutation_focus=(
                    FAMILY_FOCUS[
                        family
                    ]
                ),

                preserve_diversity=True,

                production_authority=False,
            )
        )

    return tuple(
        specs
    )


def _base_changes(
    ordinal: int,
) -> dict[
    str,
    Any,
]:
    score = _mixed_radix_value(
        ordinal,
        SCORE_THRESHOLDS,
        1,
    )

    # Keep a deterministic evidence-compatible exploration cohort. With
    # small live populations, assigning every early candidate a different
    # optional/missing-data gate can collapse the swarm to one executable
    # ruleset. Every third candidate remains able to trade from the core
    # features that are actually present, while the rest continue testing
    # confirmation-heavy specialist hypotheses.
    evidence_compatible = (ordinal % 3 == 0)

    confirmations = (
        0
        if evidence_compatible
        else _mixed_radix_value(
            ordinal,
            CONFIRMATION_COUNTS,
            len(SCORE_THRESHOLDS),
        )
    )

    buy_pressure = _mixed_radix_value(
        ordinal,
        BUY_PRESSURES,
        len(
            SCORE_THRESHOLDS
        )
        * len(
            CONFIRMATION_COUNTS
        ),
    )

    architecture = _mixed_radix_value(
        ordinal,
        tuple(
            EXIT_ARCHITECTURES
        ),
        len(
            SCORE_THRESHOLDS
        )
        * len(
            CONFIRMATION_COUNTS
        )
        * len(
            BUY_PRESSURES
        ),
    )

    stop_loss = _pick(
        STOP_LOSSES,
        ordinal,
    )

    take_profit = _pick(
        TAKE_PROFITS,
        ordinal // 3,
    )

    position_size = _pick(
        POSITION_SIZES,
        ordinal // 5,
    )

    hold_minutes = _pick(
        HOLD_MINUTES,
        ordinal // 7,
    )

    trailing_activation = _pick(
        TRAILING_ACTIVATIONS,
        ordinal // 2,
    )

    trailing_distance = _pick(
        TRAILING_DISTANCES,
        ordinal // 4,
    )

    return {
        "entry.score_threshold":
            score,

        "entry.min_confirmations":
            confirmations,

        "entry.require_breakout":
            False if evidence_compatible else bool(ordinal % 2),

        "entry.allow_pullback":
            True,

        "entry.min_buy_pressure":
            buy_pressure,

        "momentum.enabled":
            True,

        "momentum.require_acceleration":
            False if evidence_compatible else bool((ordinal // 2) % 2),

        "liquidity.require_stability":
            False if evidence_compatible else bool((ordinal // 3) % 2),

        # Baseline/generalist candidates must not require a feature that
        # raw market observations do not always provide. The dedicated
        # liquidity specialist enables this gate explicitly below.
        "liquidity.reject_deteriorating":
            False,

        "sizing.base_position_usd":
            position_size,

        "sizing.setup_quality_adjustment":
            True,

        "sizing.liquidity_adjustment":
            True,

        "sizing.risk_adjustment":
            True,

        "exit.architecture":
            architecture,

        "exit.fixed_stop_loss_pct":
            stop_loss,

        "exit.fixed_take_profit_pct":
            take_profit,

        "exit.trailing_profit_activation_pct":
            trailing_activation,

        "exit.trailing_profit_distance_pct":
            trailing_distance,

        "exit.trailing_stop_activation_pct":
            _pick(
                (
                    0.0,
                    0.025,
                    0.05,
                    0.075,
                    0.10,
                ),
                ordinal // 3,
            ),

        "exit.trailing_stop_distance_pct":
            _pick(
                TRAILING_DISTANCES,
                ordinal // 6,
            ),

        "exit.break_even_activation_pct":
            _pick(
                (
                    0.01,
                    0.025,
                    0.05,
                    0.075,
                    0.10,
                ),
                ordinal // 8,
            ),

        "exit.partial_take_profit_pct":
            _pick(
                (
                    0.025,
                    0.05,
                    0.075,
                    0.10,
                    0.15,
                ),
                ordinal // 9,
            ),

        "exit.partial_exit_fraction":
            _pick(
                (
                    0.25,
                    0.50,
                    0.75,
                ),
                ordinal // 10,
            ),

        "exit.max_hold_minutes":
            hold_minutes,

        "exit.liquidity_deterioration_exit":
            bool(
                (
                    ordinal
                    // 4
                )
                % 2
            ),

        "exit.dynamic_tightening":
            bool(
                (
                    ordinal
                    // 5
                )
                % 2
            ),

        "portfolio.max_concurrent_positions":
            _pick(
                (
                    1,
                    2,
                    3,
                    5,
                    8,
                    10,
                ),
                ordinal // 2,
            ),

        "portfolio.cooldown_minutes":
            _pick(
                (
                    0,
                    1,
                    5,
                    10,
                    15,
                    30,
                    60,
                ),
                ordinal // 3,
            ),

        "portfolio.loss_streak_limit":
            _pick(
                (
                    2,
                    3,
                    4,
                    5,
                    7,
                    10,
                ),
                ordinal // 4,
            ),

        "portfolio.max_drawdown_pct":
            _pick(
                (
                    0.10,
                    0.15,
                    0.20,
                    0.25,
                    0.30,
                    0.40,
                ),
                ordinal // 5,
            ),

        "execution.max_slippage_pct":
            _pick(
                (
                    0.01,
                    0.02,
                    0.03,
                    0.05,
                    0.075,
                ),
                ordinal // 2,
            ),

        "execution.max_latency_ms":
            _pick(
                (
                    250,
                    500,
                    1000,
                    1500,
                    2500,
                ),
                ordinal // 3,
            ),

        # Keep the deterministic evidence-compatible cohort executable
        # when decision-time edge estimates are unavailable. Specialist
        # candidates still explore positive edge thresholds.
        "execution.min_after_cost_edge_pct":
            (
                0.0
                if evidence_compatible
                else _pick(
                    (
                        0.0,
                        0.005,
                        0.01,
                        0.02,
                        0.03,
                    ),
                    ordinal // 4,
                )
            ),
    }


def _family_changes(
    family: str,
    ordinal: int,
) -> dict[
    str,
    Any,
]:
    changes = _base_changes(
        ordinal
    )

    if family == "baseline":
        return changes

    # Preserve multiple genuinely different but executable research candidates
    # in a bounded 20-member swarm. These candidates still differ in score,
    # buy-pressure, exits, sizing, and family behavior; this only prevents
    # optional feature gates from starving them when the live evidence does
    # not contain those fields. Specialist-only gates remain active on the
    # other candidates.
    evidence_compatible = (ordinal % 3 == 0)
    if evidence_compatible:
        changes["entry.min_confirmations"] = 0
        changes["entry.require_breakout"] = False
        changes["momentum.require_acceleration"] = False
        changes["liquidity.require_stability"] = False
        changes["liquidity.reject_deteriorating"] = False
        # Live evidence does not always contain a decision-time estimate of\n        # after-cost edge. The evidence-compatible cohort must not WAIT on\n        # that optional feature; fees/slippage/latency and all observed market\n        # quality/risk gates remain enforced by the evaluator.\n        changes["execution.min_after_cost_edge_pct"] = 0.0\n        changes["execution.min_edge_to_cost_ratio"] = 0.0\n
    if family == "momentum":
        changes["momentum.enabled"] = True
        if not evidence_compatible:
            changes["momentum.require_acceleration"] = bool(ordinal % 2)

    elif family == "breakout":
        if not evidence_compatible:
            changes["entry.require_breakout"] = True
        changes["entry.allow_pullback"] = False

    elif family == "pullback":
        changes[
            "entry.require_breakout"
        ] = False

        changes[
            "entry.allow_pullback"
        ] = True

    elif family == "liquidity":
        if not evidence_compatible:
            changes["liquidity.require_stability"] = True
            changes["liquidity.reject_deteriorating"] = True

    elif family == "high_confirmation":
        changes[
            "entry.min_confirmations"
        ] = _pick(
            (
                4,
                5,
                6,
            ),
            ordinal,
        )

        changes[
            "entry.score_threshold"
        ] = _pick(
            (
                65,
                70,
                75,
                80,
                85,
                90,
            ),
            ordinal,
        )

    elif family == "regime_adaptive":
        changes[
            "exit.dynamic_tightening"
        ] = True

        changes[
            "exit.liquidity_deterioration_exit"
        ] = True

    elif family == "low_frequency_high_quality":
        changes[
            "entry.score_threshold"
        ] = _pick(
            (
                75,
                80,
                85,
                90,
            ),
            ordinal,
        )

        changes[
            "entry.min_confirmations"
        ] = _pick(
            (
                4,
                5,
                6,
            ),
            ordinal,
        )

        changes[
            "risk.allowed_grades"
        ] = (
            "PASS",
        )

    elif family == "aggressive_momentum":
        changes[
            "entry.score_threshold"
        ] = _pick(
            (
                40,
                45,
                50,
                55,
                60,
            ),
            ordinal,
        )

        changes[
            "entry.min_confirmations"
        ] = _pick(
            (
                0,
                1,
                2,
                3,
            ),
            ordinal,
        )

        changes[
            "momentum.enabled"
        ] = True

    elif family == "conservative_risk":
        changes[
            "entry.score_threshold"
        ] = _pick(
            (
                70,
                75,
                80,
                85,
                90,
            ),
            ordinal,
        )

        changes[
            "risk.allowed_grades"
        ] = (
            "PASS",
        )

        changes[
            "risk.missing_data_behavior"
        ] = "REJECT"

        changes[
            "sizing.base_position_usd"
        ] = _pick(
            (
                25.0,
                50.0,
            ),
            ordinal,
        )

    elif family == "dynamic_sizing":
        changes[
            "sizing.setup_quality_adjustment"
        ] = True

        changes[
            "sizing.liquidity_adjustment"
        ] = True

        changes[
            "sizing.risk_adjustment"
        ] = True

    elif family == "adaptive_exit":
        changes[
            "exit.architecture"
        ] = _pick(
            (
                "TRAILING_PROFIT",
                "TRAILING_STOP",
                "BREAK_EVEN",
                "PARTIAL",
                "DYNAMIC",
                "MOMENTUM",
                "LIQUIDITY",
                "TIME",
            ),
            ordinal,
        )

    elif family == "fixed_vs_trailing":
        changes[
            "exit.architecture"
        ] = _pick(
            (
                "FIXED",
                "TRAILING_PROFIT",
                "TRAILING_STOP",
                "HYBRID",
            ),
            ordinal,
        )

    elif family == "hybrid_exit":
        changes[
            "exit.architecture"
        ] = "HYBRID"

        changes[
            "exit.dynamic_tightening"
        ] = True

    elif family == "novelty":
        pass

    else:
        raise ValueError(
            "Unknown specialist family: "
            f"{family}"
        )

    return changes


def build_research_candidate(
    *,
    family: str,
    generation: int,
    slot: int,
    ordinal: int,
) -> ResearchCandidate:
    if family not in FAMILY_ORDER:
        raise ValueError(
            "Unknown specialist family: "
            f"{family}"
        )

    if generation < 0:
        raise ValueError(
            "Generation cannot be negative."
        )

    if slot < 0:
        raise ValueError(
            "Slot cannot be negative."
        )

    if ordinal < 0:
        raise ValueError(
            "Ordinal cannot be negative."
        )

    seed = build_default_genome(
        strategy_id=(
            "foundry_seed_"
            + family
        ),

        family=family,
    )

    seed_fingerprint = (
        genome_fingerprint(
            seed
        )
    )

    search_ordinal = (
        ordinal
        + (
            generation
            * GENERATION_SEARCH_STRIDE
        )
    )

    genome = evolve_parameters(
        seed,
        _family_changes(
            family,
            search_ordinal,
        ),
    )

    assert_valid_genome(
        genome
    )

    fingerprint = (
        genome_fingerprint(
            genome
        )
    )

    strategy_id = (
        f"foundry_g{generation:06d}_"
        f"{family}_"
        f"{slot:04d}_"
        f"{fingerprint[-8:]}"
    )

    named_genome = replace(
        genome,
        strategy_id=strategy_id,
    )

    if (
        genome_fingerprint(
            named_genome
        )
        != fingerprint
    ):
        raise AssertionError(
            "Strategy ID unexpectedly changed "
            "the ruleset fingerprint."
        )

    candidate_id = (
        f"candidate_g{generation:06d}_"
        f"{family}_"
        f"{slot:04d}_"
        f"{fingerprint[-12:]}"
    )

    return ResearchCandidate(
        candidate_id=candidate_id,

        island_id=(
            "island_"
            + family
        ),

        family=family,

        generation=generation,

        slot=slot,

        ordinal=ordinal,

        seed_parent_fingerprint=(
            seed_fingerprint
        ),

        genome_fingerprint=(
            fingerprint
        ),

        genome=named_genome,

        research_only=True,

        production_authority=False,
    )


def candidate_counts_by_island(
    plan: ResearchSwarmPlan,
) -> dict[
    str,
    int,
]:
    counts = {
        island.island_id: 0
        for island
        in plan.islands
    }

    for candidate in plan.candidates:
        counts[
            candidate.island_id
        ] += 1

    return counts


def candidates_for_family(
    plan: ResearchSwarmPlan,
    family: str,
) -> tuple[
    ResearchCandidate,
    ...,
]:
    return tuple(
        candidate
        for candidate
        in plan.candidates
        if candidate.family == family
    )


def exit_architecture_counts(
    plan: ResearchSwarmPlan,
) -> dict[
    str,
    int,
]:
    counts = {
        architecture: 0
        for architecture
        in EXIT_ARCHITECTURES
    }

    for candidate in plan.candidates:
        architecture = (
            candidate.genome.exit.architecture
        )

        counts[
            architecture
        ] += 1

    return counts


def diversity_summary(
    plan: ResearchSwarmPlan,
) -> dict[
    str,
    Any,
]:
    fingerprints = {
        candidate.genome_fingerprint
        for candidate
        in plan.candidates
    }

    families = {
        candidate.family
        for candidate
        in plan.candidates
    }

    architectures = {
        candidate.genome.exit.architecture
        for candidate
        in plan.candidates
    }

    return {
        "candidate_count":
            len(
                plan.candidates
            ),

        "unique_rulesets":
            len(
                fingerprints
            ),

        "duplicate_rulesets":
            (
                len(
                    plan.candidates
                )
                - len(
                    fingerprints
                )
            ),

        "specialist_family_count":
            len(
                families
            ),

        "exit_architecture_count":
            len(
                architectures
            ),
    }


def validate_research_swarm(
    plan: ResearchSwarmPlan,
) -> tuple[
    str,
    ...,
]:
    errors: list[
        str
    ] = []

    if (
        plan.swarm_version
        != RESEARCH_SWARM_VERSION
    ):
        errors.append(
            "unsupported_swarm_version"
        )

    if (
        plan.island_registry_version
        != ISLAND_REGISTRY_VERSION
    ):
        errors.append(
            "unsupported_island_registry_version"
        )

    if (
        plan.target_active_population
        > MAX_ACTIVE_POPULATION
    ):
        errors.append(
            "active_population_exceeds_compute_bound"
        )

    if (
        len(
            plan.candidates
        )
        != plan.target_active_population
    ):
        errors.append(
            "candidate_count_mismatch"
        )

    if (
        tuple(
            island.family
            for island
            in plan.islands
        )
        != FAMILY_ORDER
    ):
        errors.append(
            "island_family_registry_mismatch"
        )

    candidate_ids = [
        candidate.candidate_id
        for candidate
        in plan.candidates
    ]

    if (
        len(
            candidate_ids
        )
        != len(
            set(
                candidate_ids
            )
        )
    ):
        errors.append(
            "duplicate_candidate_id"
        )

    fingerprints = [
        candidate.genome_fingerprint
        for candidate
        in plan.candidates
    ]

    if (
        len(
            fingerprints
        )
        != len(
            set(
                fingerprints
            )
        )
    ):
        errors.append(
            "duplicate_ruleset_fingerprint"
        )

    counts = candidate_counts_by_island(
        plan
    )

    island_map = {
        island.island_id:
            island
        for island
        in plan.islands
    }

    for island in plan.islands:
        if (
            counts.get(
                island.island_id,
                0,
            )
            != island.target_population
        ):
            errors.append(
                "island_population_mismatch:"
                + island.island_id
            )

        if island.production_authority:
            errors.append(
                "island_has_production_authority:"
                + island.island_id
            )

    for candidate in plan.candidates:
        island = island_map.get(
            candidate.island_id
        )

        if island is None:
            errors.append(
                "unknown_candidate_island:"
                + candidate.candidate_id
            )

            continue

        if (
            candidate.family
            != island.family
        ):
            errors.append(
                "candidate_family_mismatch:"
                + candidate.candidate_id
            )

        if (
            candidate.genome.family
            != candidate.family
        ):
            errors.append(
                "candidate_genome_family_mismatch:"
                + candidate.candidate_id
            )

        if (
            candidate.genome_fingerprint
            != genome_fingerprint(
                candidate.genome
            )
        ):
            errors.append(
                "candidate_fingerprint_mismatch:"
                + candidate.candidate_id
            )

        if validate_genome(
            candidate.genome
        ):
            errors.append(
                "candidate_invalid_genome:"
                + candidate.candidate_id
            )

        if not candidate.research_only:
            errors.append(
                "candidate_not_research_only:"
                + candidate.candidate_id
            )

        if candidate.production_authority:
            errors.append(
                "candidate_has_production_authority:"
                + candidate.candidate_id
            )

    if not plan.active_compute_bounded:
        errors.append(
            "active_compute_not_bounded"
        )

    if plan.lifetime_research_bounded:
        errors.append(
            "fixed_lifetime_shutdown_forbidden"
        )

    if not plan.realistic_execution_required:
        errors.append(
            "realistic_execution_required"
        )

    if plan.automatic_production_promotion:
        errors.append(
            "automatic_production_promotion_forbidden"
        )

    if plan.champion_mutation_authority:
        errors.append(
            "champion_mutation_forbidden"
        )

    if plan.wallet_authority:
        errors.append(
            "wallet_authority_forbidden"
        )

    if plan.real_money_execution_authority:
        errors.append(
            "real_money_execution_forbidden"
        )

    return tuple(
        sorted(
            set(
                errors
            )
        )
    )


def build_research_swarm(
    *,
    generation: int = 0,

    target_active_population: int = (
        DEFAULT_ACTIVE_POPULATION
    ),
) -> ResearchSwarmPlan:
    if generation < 0:
        raise ValueError(
            "Generation cannot be negative."
        )

    islands = (
        build_default_island_specs(
            target_active_population
        )
    )

    candidates: list[
        ResearchCandidate
    ] = []

    ordinal = 0

    for island in islands:
        for slot in range(
            island.target_population
        ):
            candidates.append(
                build_research_candidate(
                    family=island.family,

                    generation=generation,

                    slot=slot,

                    ordinal=ordinal,
                )
            )

            ordinal += 1

    plan = ResearchSwarmPlan(
        swarm_version=(
            RESEARCH_SWARM_VERSION
        ),

        island_registry_version=(
            ISLAND_REGISTRY_VERSION
        ),

        generation=generation,

        target_active_population=(
            target_active_population
        ),

        islands=islands,

        candidates=tuple(
            candidates
        ),

        simulated_research_capital_mode=(
            "unlimited_simulated_research_capacity"
        ),

        active_compute_bounded=True,

        lifetime_research_bounded=False,

        realistic_execution_required=True,

        automatic_production_promotion=False,

        champion_mutation_authority=False,

        wallet_authority=False,

        real_money_execution_authority=False,
    )

    errors = validate_research_swarm(
        plan
    )

    if errors:
        raise ValueError(
            "Invalid Foundry research swarm: "
            + ", ".join(
                errors
            )
        )

    return plan


def swarm_manifest(
) -> dict[
    str,
    Any,
]:
    islands = (
        build_default_island_specs()
    )

    return {
        "swarm_version":
            RESEARCH_SWARM_VERSION,

        "island_registry_version":
            ISLAND_REGISTRY_VERSION,

        "default_active_population":
            DEFAULT_ACTIVE_POPULATION,

        "maximum_active_population":
            MAX_ACTIVE_POPULATION,

        "specialist_island_count":
            len(
                islands
            ),

        "specialist_families":
            list(
                FAMILY_ORDER
            ),

        "scale": {
            "active_compute_bounded":
                True,

            "lifetime_research_bounded":
                False,

            "simulated_research_capital_mode":
                "unlimited_simulated_research_capacity",

            "realistic_execution_required":
                True,
        },

        "authority": {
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
        },

        "scientific_rules": {
            "candidate_identity_is_ruleset_based":
                True,

            "duplicate_active_rulesets_blocked":
                True,

            "specialist_diversity_preserved":
                True,

            "fixed_vs_trailing_dedicated_island":
                True,

            "hybrid_exit_dedicated_island":
                True,

            "candidate_generation_does_not_create_independent_market_evidence":
                True,

            "candidate_generation_does_not_mutate_production":
                True,
        },
    }
