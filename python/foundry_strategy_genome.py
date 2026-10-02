from __future__ import annotations

import hashlib
import json

from dataclasses import dataclass, fields, is_dataclass, replace
from typing import Any, Mapping, Sequence


STRATEGY_GENOME_VERSION = (
    "phase24_foundry_strategy_genome_v2"
)

SEARCH_SPACE_REGISTRY_VERSION = (
    "phase24_foundry_search_space_registry_v1"
)

READ_ONLY = True

AUTOMATIC_PRODUCTION_PROMOTION_ALLOWED = False
CHAMPION_MUTATION_ALLOWED = False
PAPER_HISTORY_MUTATION_ALLOWED = False
WALLET_AUTHORITY = False
REAL_MONEY_EXECUTION_ALLOWED = False


EXIT_ARCHITECTURES = (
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
)

RISK_MISSING_BEHAVIORS = (
    "REJECT",
    "WAIT",
)

LIQUIDITY_GRADES = (
    "A",
    "B",
    "C",
    "D",
    "E",
    "F",
)


@dataclass(frozen=True)
class EntryGenome:
    score_threshold: int = 60
    min_confirmations: int = 3
    min_confirmation_quality: float = 0.0

    require_breakout: bool = False
    allow_pullback: bool = True

    min_buy_pressure: float = 0.50
    min_volume_velocity_ratio: float = 0.0
    min_transactions_24h: int = 0
    min_token_age_minutes: float = 0.0
    max_token_age_minutes: float = 1000000000.0

    wait_on_missing_confirmation: bool = True


@dataclass(frozen=True)
class MomentumGenome:
    enabled: bool = True

    weight_1m: float = 0.25
    weight_5m: float = 0.35
    weight_15m: float = 0.40

    min_composite_score: float = 0.0
    min_buy_pressure_5m: float = 0.0
    min_price_change_5m_pct: float = -100.0
    max_price_change_1m_pct: float = 1000.0

    require_acceleration: bool = False


@dataclass(frozen=True)
class LiquidityGenome:
    min_liquidity_usd: float = 10000.0

    minimum_grade: str = "D"

    min_turnover: float = 0.0
    min_quality_score: float = 0.0

    require_stability: bool = False
    reject_deteriorating: bool = True


@dataclass(frozen=True)
class RiskGenome:
    allowed_grades: tuple[str, ...] = (
        "PASS",
        "WARN",
    )

    max_risk_score: float = 100.0
    missing_data_behavior: str = "WAIT"


@dataclass(frozen=True)
class RegimeGenome:
    allowed_regimes: tuple[str, ...] = (
        "TRENDING",
        "CHOPPY",
        "HIGH_VOLATILITY",
        "UNKNOWN",
    )

    blocked_regimes: tuple[str, ...] = (
        "LOW_LIQUIDITY",
    )


@dataclass(frozen=True)
class SizingGenome:
    base_position_usd: float = 100.0

    min_position_usd: float = 25.0
    max_position_usd: float = 125.0

    setup_quality_adjustment: bool = True
    liquidity_adjustment: bool = True
    risk_adjustment: bool = True
    min_setup_quality_score: float = 0.0

    max_liquidity_utilization_pct: float = 0.02


@dataclass(frozen=True)
class RegimeExitProfile:
    regime: str

    take_profit_pct: float | None = None
    stop_loss_pct: float | None = None

    trailing_activation_pct: float | None = None
    trailing_distance_pct: float | None = None

    max_hold_minutes: int | None = None


@dataclass(frozen=True)
class ExitGenome:
    architecture: str = "FIXED"

    fixed_stop_loss_pct: float = 0.20
    fixed_take_profit_pct: float = 0.05

    trailing_profit_activation_pct: float = 0.05
    trailing_profit_distance_pct: float = 0.02

    trailing_stop_activation_pct: float = 0.03
    trailing_stop_distance_pct: float = 0.02

    break_even_activation_pct: float = 0.03

    partial_take_profit_pct: float = 0.05
    partial_exit_fraction: float = 0.50

    max_hold_minutes: int = 120

    momentum_exit_threshold: float = -0.10

    liquidity_deterioration_exit: bool = False

    dynamic_tightening: bool = False

    regime_adaptive: bool = False

    regime_profiles: tuple[
        RegimeExitProfile,
        ...,
    ] = ()


@dataclass(frozen=True)
class PortfolioGenome:
    max_concurrent_positions: int = 5
    max_same_regime_positions: int = 0

    cooldown_minutes: int = 0

    loss_streak_limit: int = 5

    max_drawdown_pct: float = 0.30


@dataclass(frozen=True)
class ExecutionGenome:
    # These are realistic evaluation/execution constraints.
    #
    # Fee schedule and network fee are intentionally NOT
    # evolvable search dimensions. A strategy is not allowed
    # to "improve" by choosing unrealistically cheap execution.

    max_slippage_pct: float = 0.05

    fee_rate: float = 0.003
    network_fee_usd: float = 0.01

    max_latency_ms: int = 1500

    min_liquidity_usd: float = 5000.0

    max_liquidity_utilization_pct: float = 0.02

    min_after_cost_edge_pct: float = 0.0
    max_expected_round_trip_cost_pct: float = 1.0
    min_edge_to_cost_ratio: float = 0.0


@dataclass(frozen=True)
class StrategyGenomeV2:
    strategy_id: str
    family: str

    entry: EntryGenome = EntryGenome()
    momentum: MomentumGenome = MomentumGenome()
    liquidity: LiquidityGenome = LiquidityGenome()
    risk: RiskGenome = RiskGenome()
    regime: RegimeGenome = RegimeGenome()
    sizing: SizingGenome = SizingGenome()
    exit: ExitGenome = ExitGenome()
    portfolio: PortfolioGenome = PortfolioGenome()
    execution: ExecutionGenome = ExecutionGenome()

    genome_version: str = STRATEGY_GENOME_VERSION


@dataclass(frozen=True)
class ParameterSpec:
    path: str
    kind: str

    values: tuple[Any, ...] = ()

    minimum: float | int | None = None
    maximum: float | int | None = None
    step: float | int | None = None

    research_only: bool = True


@dataclass(frozen=True)
class SearchSpaceRegistry:
    registry_version: str

    dimensions: tuple[
        ParameterSpec,
        ...,
    ]

    exit_architectures: tuple[str, ...]

    specialist_families: tuple[str, ...]

    constraints: tuple[str, ...]

    locked_evaluation_fields: tuple[str, ...]

    active_population_bounded: bool

    # False means there is no artificial lifetime experiment
    # counter that permanently stops Foundry research.
    lifetime_candidate_count_bounded: bool

    production_authority: bool


def _primitive(
    value: Any,
) -> Any:
    if is_dataclass(value):
        return {
            field.name:
                _primitive(
                    getattr(
                        value,
                        field.name,
                    )
                )
            for field
            in fields(value)
        }

    if isinstance(
        value,
        Mapping,
    ):
        return {
            str(key):
                _primitive(item)
            for key, item
            in sorted(
                value.items(),
                key=lambda pair:
                    str(pair[0]),
            )
        }

    if isinstance(
        value,
        (tuple, list),
    ):
        return [
            _primitive(item)
            for item
            in value
        ]

    return value


def canonical_genome_payload(
    genome: StrategyGenomeV2,
    *,
    include_strategy_id: bool = False,
) -> dict[str, Any]:
    payload = _primitive(
        genome
    )

    if not include_strategy_id:
        payload.pop(
            "strategy_id",
            None,
        )

    return payload


def genome_fingerprint(
    genome: StrategyGenomeV2,
) -> str:
    encoded = json.dumps(
        canonical_genome_payload(
            genome
        ),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )

    digest = hashlib.sha256(
        encoded.encode("utf-8")
    ).hexdigest()

    return (
        "genome_"
        + digest[:32]
    )


def validate_genome(
    genome: StrategyGenomeV2,
) -> tuple[str, ...]:
    errors: list[str] = []

    if (
        genome.genome_version
        != STRATEGY_GENOME_VERSION
    ):
        errors.append(
            "unsupported_genome_version"
        )

    if not genome.strategy_id.strip():
        errors.append(
            "strategy_id_required"
        )

    if not genome.family.strip():
        errors.append(
            "family_required"
        )

    if not (
        0
        <= genome.entry.score_threshold
        <= 100
    ):
        errors.append(
            "entry.score_threshold_out_of_range"
        )

    if not (
        0
        <= genome.entry.min_confirmations
        <= 10
    ):
        errors.append(
            "entry.min_confirmations_out_of_range"
        )

    if not (
        0
        <= genome.entry.min_buy_pressure
        <= 1
    ):
        errors.append(
            "entry.min_buy_pressure_out_of_range"
        )

    if genome.entry.min_volume_velocity_ratio < 0:
        errors.append("entry.min_volume_velocity_ratio_negative")
    if genome.entry.min_transactions_24h < 0:
        errors.append("entry.min_transactions_24h_negative")
    if genome.entry.min_token_age_minutes < 0:
        errors.append("entry.min_token_age_minutes_negative")
    if genome.entry.max_token_age_minutes <= genome.entry.min_token_age_minutes:
        errors.append("entry.token_age_bounds_invalid")

    bounded_0_100 = (
        ("entry.min_confirmation_quality", genome.entry.min_confirmation_quality),
        ("liquidity.min_quality_score", genome.liquidity.min_quality_score),
        ("risk.max_risk_score", genome.risk.max_risk_score),
        ("sizing.min_setup_quality_score", genome.sizing.min_setup_quality_score),
    )

    for path, value in bounded_0_100:
        if not 0 <= value <= 100:
            errors.append(f"{path}_out_of_range")

    if not 0 <= genome.momentum.min_buy_pressure_5m <= 1:
        errors.append("momentum.min_buy_pressure_5m_out_of_range")

    if genome.momentum.min_price_change_5m_pct > genome.momentum.max_price_change_1m_pct:
        errors.append("momentum.price_change_bounds_invalid")

    weights = (
        genome.momentum.weight_1m,
        genome.momentum.weight_5m,
        genome.momentum.weight_15m,
    )

    if any(
        weight < 0
        for weight
        in weights
    ):
        errors.append(
            "momentum.weights_negative"
        )

    if (
        genome.momentum.enabled
        and abs(
            sum(weights)
            - 1.0
        )
        > 1e-9
    ):
        errors.append(
            "momentum.weights_must_sum_to_one"
        )

    if (
        genome.liquidity.minimum_grade
        not in LIQUIDITY_GRADES
    ):
        errors.append(
            "liquidity.minimum_grade_invalid"
        )

    if (
        genome.liquidity.min_liquidity_usd
        < 0
    ):
        errors.append(
            "liquidity.min_liquidity_usd_negative"
        )

    if (
        genome.risk.missing_data_behavior
        not in RISK_MISSING_BEHAVIORS
    ):
        errors.append(
            "risk.missing_data_behavior_invalid"
        )

    if (
        set(
            genome.regime.allowed_regimes
        )
        & set(
            genome.regime.blocked_regimes
        )
    ):
        errors.append(
            "regime.allowed_blocked_overlap"
        )

    if (
        genome.sizing.min_position_usd
        <= 0
    ):
        errors.append(
            "sizing.min_position_usd_nonpositive"
        )

    if not (
        genome.sizing.min_position_usd
        <= genome.sizing.base_position_usd
        <= genome.sizing.max_position_usd
    ):
        errors.append(
            "sizing.position_bounds_invalid"
        )

    if not (
        0
        < genome.sizing.max_liquidity_utilization_pct
        <= 1
    ):
        errors.append(
            "sizing.max_liquidity_utilization_pct_invalid"
        )

    if (
        genome.exit.architecture
        not in EXIT_ARCHITECTURES
    ):
        errors.append(
            "exit.architecture_invalid"
        )

    exit_nonnegative = (
        "fixed_stop_loss_pct",
        "fixed_take_profit_pct",
        "trailing_profit_activation_pct",
        "trailing_profit_distance_pct",
        "trailing_stop_activation_pct",
        "trailing_stop_distance_pct",
        "break_even_activation_pct",
        "partial_take_profit_pct",
    )

    for name in exit_nonnegative:
        if (
            getattr(
                genome.exit,
                name,
            )
            < 0
        ):
            errors.append(
                f"exit.{name}_negative"
            )

    if not (
        0
        < genome.exit.partial_exit_fraction
        <= 1
    ):
        errors.append(
            "exit.partial_exit_fraction_invalid"
        )

    if (
        genome.exit.max_hold_minutes
        <= 0
    ):
        errors.append(
            "exit.max_hold_minutes_nonpositive"
        )

    profile_regimes = [
        profile.regime
        for profile
        in genome.exit.regime_profiles
    ]

    if (
        len(profile_regimes)
        != len(
            set(
                profile_regimes
            )
        )
    ):
        errors.append(
            "exit.duplicate_regime_profile"
        )

    if (
        genome.exit.regime_profiles
        and not genome.exit.regime_adaptive
    ):
        errors.append(
            "exit.regime_profiles_require_regime_adaptive"
        )

    for profile in genome.exit.regime_profiles:
        if not profile.regime.strip():
            errors.append(
                "exit.regime_profile_requires_regime"
            )

        for name in (
            "take_profit_pct",
            "stop_loss_pct",
            "trailing_activation_pct",
            "trailing_distance_pct",
        ):
            value = getattr(
                profile,
                name,
            )

            if (
                value is not None
                and value < 0
            ):
                errors.append(
                    "exit.regime_profile."
                    f"{name}_negative"
                )

        if (
            profile.max_hold_minutes
            is not None
            and profile.max_hold_minutes
            <= 0
        ):
            errors.append(
                "exit.regime_profile."
                "max_hold_minutes_nonpositive"
            )

    if (
        genome.portfolio.max_concurrent_positions
        <= 0
    ):
        errors.append(
            "portfolio.max_concurrent_positions_nonpositive"
        )

    if genome.portfolio.max_same_regime_positions < 0:
        errors.append("portfolio.max_same_regime_positions_negative")

    if (
        genome.portfolio.cooldown_minutes
        < 0
    ):
        errors.append(
            "portfolio.cooldown_minutes_negative"
        )

    if (
        genome.portfolio.loss_streak_limit
        <= 0
    ):
        errors.append(
            "portfolio.loss_streak_limit_nonpositive"
        )

    if not (
        0
        < genome.portfolio.max_drawdown_pct
        <= 1
    ):
        errors.append(
            "portfolio.max_drawdown_pct_invalid"
        )

    if not (
        0
        <= genome.execution.max_slippage_pct
        <= 1
    ):
        errors.append(
            "execution.max_slippage_pct_invalid"
        )

    if not 0 <= genome.execution.max_expected_round_trip_cost_pct <= 1:
        errors.append("execution.max_expected_round_trip_cost_pct_invalid")

    if genome.execution.min_edge_to_cost_ratio < 0:
        errors.append("execution.min_edge_to_cost_ratio_negative")

    if (
        genome.execution.fee_rate
        < 0
        or genome.execution.network_fee_usd
        < 0
    ):
        errors.append(
            "execution.fees_negative"
        )

    if (
        genome.execution.max_latency_ms
        < 0
    ):
        errors.append(
            "execution.max_latency_ms_negative"
        )

    if (
        genome.execution.min_liquidity_usd
        < 0
    ):
        errors.append(
            "execution.min_liquidity_usd_negative"
        )

    if not (
        0
        < genome.execution.max_liquidity_utilization_pct
        <= 1
    ):
        errors.append(
            "execution.max_liquidity_utilization_pct_invalid"
        )

    return tuple(
        sorted(
            set(errors)
        )
    )


def assert_valid_genome(
    genome: StrategyGenomeV2,
) -> StrategyGenomeV2:
    errors = validate_genome(
        genome
    )

    if errors:
        raise ValueError(
            "Invalid Strategy Genome V2: "
            + ", ".join(errors)
        )

    return genome


def build_default_genome(
    strategy_id: str = "foundry_baseline_v2",
    family: str = "baseline",
) -> StrategyGenomeV2:
    return assert_valid_genome(
        StrategyGenomeV2(
            strategy_id=strategy_id,
            family=family,
        )
    )


def build_search_space_registry(
) -> SearchSpaceRegistry:
    dimensions = (
        ParameterSpec(
            "entry.score_threshold",
            "integer",
            minimum=40,
            maximum=90,
            step=5,
        ),

        ParameterSpec(
            "entry.min_confirmations",
            "integer",
            minimum=0,
            maximum=6,
            step=1,
        ),

        ParameterSpec(
            "entry.min_confirmation_quality",
            "float",
            values=(0.0, 50.0, 60.0, 70.0, 80.0, 90.0),
        ),

        ParameterSpec(
            "entry.require_breakout",
            "boolean",
            values=(
                False,
                True,
            ),
        ),

        ParameterSpec(
            "entry.allow_pullback",
            "boolean",
            values=(
                False,
                True,
            ),
        ),

        ParameterSpec(
            "entry.min_buy_pressure",
            "float",
            minimum=0.45,
            maximum=0.80,
            step=0.05,
        ),

        ParameterSpec(
            "entry.min_volume_velocity_ratio",
            "float",
            values=(0.0, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0),
        ),

        ParameterSpec(
            "entry.min_transactions_24h",
            "integer",
            values=(0, 25, 50, 100, 200, 500, 1000),
        ),

        ParameterSpec(
            "entry.min_token_age_minutes",
            "float",
            values=(0.0, 5.0, 15.0, 30.0, 60.0, 180.0, 720.0),
        ),

        ParameterSpec(
            "entry.max_token_age_minutes",
            "float",
            values=(60.0, 180.0, 720.0, 1440.0, 4320.0, 10080.0, 1000000000.0),
        ),

        ParameterSpec(
            "momentum.enabled",
            "boolean",
            values=(
                False,
                True,
            ),
        ),

        ParameterSpec(
            "momentum.weight_1m",
            "float",
            minimum=0.0,
            maximum=1.0,
            step=0.05,
        ),

        ParameterSpec(
            "momentum.weight_5m",
            "float",
            minimum=0.0,
            maximum=1.0,
            step=0.05,
        ),

        ParameterSpec(
            "momentum.weight_15m",
            "float",
            minimum=0.0,
            maximum=1.0,
            step=0.05,
        ),

        ParameterSpec(
            "momentum.min_composite_score",
            "float",
            minimum=-1.0,
            maximum=1.0,
            step=0.05,
        ),

        ParameterSpec(
            "momentum.min_buy_pressure_5m",
            "float",
            values=(0.0, 0.50, 0.55, 0.60, 0.65, 0.70),
        ),

        ParameterSpec(
            "momentum.min_price_change_5m_pct",
            "float",
            values=(-100.0, 0.0, 1.0, 2.5, 5.0, 7.5, 10.0),
        ),

        ParameterSpec(
            "momentum.max_price_change_1m_pct",
            "float",
            values=(10.0, 20.0, 30.0, 50.0, 75.0, 100.0, 1000.0),
        ),

        ParameterSpec(
            "momentum.require_acceleration",
            "boolean",
            values=(
                False,
                True,
            ),
        ),

        ParameterSpec(
            "liquidity.min_liquidity_usd",
            "float",
            values=(
                5000.0,
                10000.0,
                20000.0,
                30000.0,
                50000.0,
                100000.0,
            ),
        ),

        ParameterSpec(
            "liquidity.minimum_grade",
            "categorical",
            values=LIQUIDITY_GRADES,
        ),

        ParameterSpec(
            "liquidity.min_turnover",
            "float",
            minimum=0.0,
            maximum=10.0,
            step=0.25,
        ),

        ParameterSpec(
            "liquidity.min_quality_score",
            "float",
            values=(0.0, 40.0, 50.0, 60.0, 70.0, 80.0, 90.0),
        ),

        ParameterSpec(
            "liquidity.require_stability",
            "boolean",
            values=(
                False,
                True,
            ),
        ),

        ParameterSpec(
            "liquidity.reject_deteriorating",
            "boolean",
            values=(
                False,
                True,
            ),
        ),

        ParameterSpec(
            "risk.allowed_grades",
            "categorical_set",
            values=(
                (
                    "PASS",
                ),
                (
                    "PASS",
                    "WARN",
                ),
            ),
        ),

        ParameterSpec(
            "risk.max_risk_score",
            "float",
            values=(20.0, 30.0, 40.0, 50.0, 60.0, 75.0, 100.0),
        ),

        ParameterSpec(
            "risk.missing_data_behavior",
            "categorical",
            values=RISK_MISSING_BEHAVIORS,
        ),

        ParameterSpec(
            "regime.allowed_regimes",
            "categorical_set",
            values=(
                (
                    "TRENDING",
                ),
                (
                    "TRENDING",
                    "CHOPPY",
                ),
                (
                    "TRENDING",
                    "HIGH_VOLATILITY",
                ),
                (
                    "TRENDING",
                    "CHOPPY",
                    "HIGH_VOLATILITY",
                    "UNKNOWN",
                ),
            ),
        ),

        ParameterSpec(
            "sizing.base_position_usd",
            "float",
            values=(
                25.0,
                50.0,
                75.0,
                100.0,
                125.0,
            ),
        ),

        ParameterSpec(
            "sizing.setup_quality_adjustment",
            "boolean",
            values=(
                False,
                True,
            ),
        ),

        ParameterSpec(
            "sizing.liquidity_adjustment",
            "boolean",
            values=(
                False,
                True,
            ),
        ),

        ParameterSpec(
            "sizing.risk_adjustment",
            "boolean",
            values=(
                False,
                True,
            ),
        ),

        ParameterSpec(
            "sizing.min_setup_quality_score",
            "float",
            values=(0.0, 50.0, 60.0, 70.0, 80.0, 90.0),
        ),

        ParameterSpec(
            "exit.architecture",
            "categorical",
            values=EXIT_ARCHITECTURES,
        ),

        ParameterSpec(
            "exit.fixed_stop_loss_pct",
            "float",
            values=(
                0.05,
                0.075,
                0.10,
                0.125,
                0.15,
                0.20,
                0.25,
            ),
        ),

        ParameterSpec(
            "exit.fixed_take_profit_pct",
            "float",
            values=(
                0.025,
                0.05,
                0.075,
                0.10,
                0.15,
                0.20,
                0.30,
            ),
        ),

        ParameterSpec(
            "exit.trailing_profit_activation_pct",
            "float",
            values=(
                0.025,
                0.05,
                0.075,
                0.10,
                0.15,
            ),
        ),

        ParameterSpec(
            "exit.trailing_profit_distance_pct",
            "float",
            values=(
                0.01,
                0.02,
                0.03,
                0.05,
                0.075,
            ),
        ),

        ParameterSpec(
            "exit.trailing_stop_activation_pct",
            "float",
            values=(
                0.0,
                0.025,
                0.05,
                0.075,
                0.10,
            ),
        ),

        ParameterSpec(
            "exit.trailing_stop_distance_pct",
            "float",
            values=(
                0.01,
                0.02,
                0.03,
                0.05,
                0.075,
            ),
        ),

        ParameterSpec(
            "exit.break_even_activation_pct",
            "float",
            values=(
                0.01,
                0.025,
                0.05,
                0.075,
                0.10,
            ),
        ),

        ParameterSpec(
            "exit.partial_take_profit_pct",
            "float",
            values=(
                0.025,
                0.05,
                0.075,
                0.10,
                0.15,
            ),
        ),

        ParameterSpec(
            "exit.partial_exit_fraction",
            "float",
            values=(
                0.25,
                0.50,
                0.75,
            ),
        ),

        ParameterSpec(
            "exit.max_hold_minutes",
            "integer",
            values=(
                5,
                10,
                15,
                30,
                60,
                120,
                240,
                480,
            ),
        ),

        ParameterSpec(
            "exit.momentum_exit_threshold",
            "float",
            minimum=-1.0,
            maximum=0.0,
            step=0.05,
        ),

        ParameterSpec(
            "exit.liquidity_deterioration_exit",
            "boolean",
            values=(
                False,
                True,
            ),
        ),

        ParameterSpec(
            "exit.dynamic_tightening",
            "boolean",
            values=(
                False,
                True,
            ),
        ),

        ParameterSpec(
            "exit.regime_adaptive",
            "boolean",
            values=(
                False,
                True,
            ),
        ),

        ParameterSpec(
            "exit.regime_profiles",
            "structured_regime_profiles",
        ),

        ParameterSpec(
            "portfolio.max_concurrent_positions",
            "integer",
            values=(
                1,
                2,
                3,
                5,
                8,
                10,
            ),
        ),

        ParameterSpec(
            "portfolio.max_same_regime_positions",
            "integer",
            values=(1, 2, 3, 5, 8, 10),
        ),

        ParameterSpec(
            "portfolio.cooldown_minutes",
            "integer",
            values=(
                0,
                1,
                5,
                10,
                15,
                30,
                60,
            ),
        ),

        ParameterSpec(
            "portfolio.loss_streak_limit",
            "integer",
            values=(
                2,
                3,
                4,
                5,
                7,
                10,
            ),
        ),

        ParameterSpec(
            "portfolio.max_drawdown_pct",
            "float",
            values=(
                0.10,
                0.15,
                0.20,
                0.25,
                0.30,
                0.40,
            ),
        ),

        ParameterSpec(
            "execution.max_slippage_pct",
            "float",
            values=(
                0.01,
                0.02,
                0.03,
                0.05,
                0.075,
            ),
        ),

        ParameterSpec(
            "execution.max_latency_ms",
            "integer",
            values=(
                250,
                500,
                1000,
                1500,
                2500,
            ),
        ),

        ParameterSpec(
            "execution.max_expected_round_trip_cost_pct",
            "float",
            values=(0.01, 0.02, 0.03, 0.05, 0.075, 0.10, 0.15),
        ),

        ParameterSpec(
            "execution.min_edge_to_cost_ratio",
            "float",
            values=(0.0, 1.25, 1.5, 2.0, 2.5, 3.0, 4.0),
        ),

        ParameterSpec(
            "execution.min_after_cost_edge_pct",
            "float",
            values=(
                0.0,
                0.005,
                0.01,
                0.02,
                0.03,
            ),
        ),
    )

    return SearchSpaceRegistry(
        registry_version=(
            SEARCH_SPACE_REGISTRY_VERSION
        ),

        dimensions=dimensions,

        exit_architectures=(
            EXIT_ARCHITECTURES
        ),

        specialist_families=(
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
        ),

        constraints=(
            "momentum_weights_sum_to_one_when_enabled",
            "position_size_respects_min_base_max",
            "position_size_respects_liquidity_utilization",
            "exit_parameters_nonnegative",
            "partial_exit_fraction_in_0_1",
            "regime_profiles_require_regime_adaptive",
            "allowed_and_blocked_regimes_do_not_overlap",
            "research_capital_does_not_override_execution_capacity",
            "after_cost_edge_is_evaluated_under_execution_assumptions",
            "automatic_production_promotion_is_forbidden",
        ),

        locked_evaluation_fields=(
            "execution.fee_rate",
            "execution.network_fee_usd",
            "execution.min_liquidity_usd",
            "execution.max_liquidity_utilization_pct",
        ),

        active_population_bounded=True,

        lifetime_candidate_count_bounded=False,

        production_authority=False,
    )


def _spec_by_path(
    registry: SearchSpaceRegistry,
) -> dict[str, ParameterSpec]:
    return {
        item.path:
            item
        for item
        in registry.dimensions
    }


def _value_in_spec(
    spec: ParameterSpec,
    value: Any,
) -> bool:
    if (
        spec.kind
        == "structured_regime_profiles"
        and not isinstance(
            value,
            tuple,
        )
    ):
        return False

    if (
        spec.values
        and value not in spec.values
    ):
        return False

    if spec.minimum is not None:
        try:
            if value < spec.minimum:
                return False
        except TypeError:
            return False

    if spec.maximum is not None:
        try:
            if value > spec.maximum:
                return False
        except TypeError:
            return False

    if (
        spec.step is not None
        and spec.minimum is not None
    ):
        try:
            steps = (
                float(value)
                - float(spec.minimum)
            ) / float(spec.step)

            if (
                abs(
                    steps
                    - round(steps)
                )
                > 1e-8
            ):
                return False

        except (
            TypeError,
            ValueError,
            ZeroDivisionError,
        ):
            return False

    return True


def _replace_nested_dataclass(
    obj: Any,
    parts: Sequence[str],
    value: Any,
) -> Any:
    if not parts:
        return value

    head = parts[0]

    if (
        not is_dataclass(obj)
        or not hasattr(
            obj,
            head,
        )
    ):
        raise KeyError(
            "Unknown genome path component: "
            + head
        )

    current = getattr(
        obj,
        head,
    )

    replacement = (
        _replace_nested_dataclass(
            current,
            parts[1:],
            value,
        )
    )

    return replace(
        obj,
        **{
            head:
                replacement
        },
    )


def evolve_parameters(
    genome: StrategyGenomeV2,
    changes: Mapping[str, Any],
    *,
    registry: SearchSpaceRegistry | None = None,
) -> StrategyGenomeV2:
    """
    Apply one atomic set of search-space changes.

    Batch mutation is important for coupled parameters such
    as the three MTF momentum weights: the final candidate is
    validated only after all requested changes are applied.
    """

    registry = (
        registry
        or build_search_space_registry()
    )

    specs = _spec_by_path(
        registry
    )

    candidate = genome

    for path in sorted(changes):
        spec = specs.get(
            path
        )

        if spec is None:
            raise KeyError(
                "Path is not evolvable in registry: "
                + path
            )

        value = changes[path]

        if not _value_in_spec(
            spec,
            value,
        ):
            raise ValueError(
                f"Value {value!r} is outside "
                f"search-space contract for {path}"
            )

        candidate = (
            _replace_nested_dataclass(
                candidate,
                path.split("."),
                value,
            )
        )

    return assert_valid_genome(
        candidate
    )


def search_space_manifest(
) -> dict[str, Any]:
    registry = (
        build_search_space_registry()
    )

    return {
        "genome_version":
            STRATEGY_GENOME_VERSION,

        "registry_version":
            registry.registry_version,

        "dimension_count":
            len(
                registry.dimensions
            ),

        "dimension_paths": [
            item.path
            for item
            in registry.dimensions
        ],

        "exit_architectures":
            list(
                registry.exit_architectures
            ),

        "specialist_families":
            list(
                registry.specialist_families
            ),

        "constraints":
            list(
                registry.constraints
            ),

        "locked_evaluation_fields":
            list(
                registry.locked_evaluation_fields
            ),

        "scale": {
            "active_population_bounded":
                registry.active_population_bounded,

            "lifetime_candidate_count_bounded":
                registry.lifetime_candidate_count_bounded,
        },

        "authority": {
            "read_only":
                READ_ONLY,

            "automatic_production_promotion":
                AUTOMATIC_PRODUCTION_PROMOTION_ALLOWED,

            "champion_mutation":
                CHAMPION_MUTATION_ALLOWED,

            "paper_history_mutation":
                PAPER_HISTORY_MUTATION_ALLOWED,

            "wallet_authority":
                WALLET_AUTHORITY,

            "real_money_execution":
                REAL_MONEY_EXECUTION_ALLOWED,

            "registry_production_authority":
                registry.production_authority,
        },
    }