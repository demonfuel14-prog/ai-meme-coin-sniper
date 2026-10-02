from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
import hashlib
import json
from typing import Any, Iterable, Mapping

from python.foundry_research_swarm import (
    ResearchCandidate,
    ResearchSwarmPlan,
)


EVALUATION_ENGINE_VERSION = (
    "phase24_foundry_candidate_evaluation_v1"
)

FEATURE_SNAPSHOT_SCHEMA_VERSION = (
    "phase24_foundry_candidate_feature_snapshot_v1"
)

EVALUATION_SCHEMA_VERSION = (
    "phase24_foundry_candidate_evaluation_v1"
)

BATCH_SCHEMA_VERSION = (
    "phase24_foundry_opportunity_evaluation_batch_v1"
)

ACCOUNTING_SCHEMA_VERSION = (
    "phase24_foundry_correlated_evidence_accounting_v1"
)


AUTOMATIC_PRODUCTION_PROMOTION_ALLOWED = False
CHAMPION_MUTATION_ALLOWED = False
PAPER_HISTORY_MUTATION_ALLOWED = False
WALLET_AUTHORITY = False
REAL_MONEY_EXECUTION_ALLOWED = False


class CandidateAction(
    str,
    Enum,
):
    ENTER = "ENTER"
    WAIT = "WAIT"
    REJECT = "REJECT"


BLOCKED_DECISION_FEATURES = frozenset(
    {
        "outcome",
        "realized_outcome",
        "counterfactual_outcome",
        "realized_pnl",
        "realized_pnl_pct",
        "profit",
        "loss",
        "pnl",
        "exit_price",
        "exit_reason",
        "future_price",
        "future_return",
        "future_outcome",
        "mfe",
        "mae",
    }
)


@dataclass(
    frozen=True
)
class CandidateFeatureSnapshot:
    schema_version: str

    opportunity_id: str
    correlation_group_id: str
    context_id: str

    decision_at: str

    base_score: float | None

    confirmation_count: int | None

    breakout: bool | None
    pullback: bool | None
    buy_pressure: float | None
    confirmation_quality: float | None

    momentum_acceleration: bool | None
    buy_pressure_5m: float | None
    price_change_5m_pct: float | None
    price_change_1m_pct: float | None

    liquidity_usd: float | None
    liquidity_stable: bool | None
    liquidity_deteriorating: bool | None
    liquidity_quality_score: float | None

    risk_grade: str | None
    risk_score: float | None
    regime: str | None

    setup_quality: float | None
    same_regime_open_positions: int | None

    expected_slippage_pct: float | None
    expected_round_trip_cost_pct: float | None
    expected_latency_ms: int | None
    expected_after_cost_edge_pct: float | None
    volume_velocity_ratio_m5_vs_h1: float | None
    token_age_minutes: float | None
    transactions_24h: int | None


@dataclass(
    frozen=True
)
class CandidateEvaluation:
    schema_version: str

    evaluation_id: str

    candidate_id: str
    strategy_id: str
    family: str

    generation: int
    slot: int

    ruleset_fingerprint: str

    opportunity_id: str
    correlation_group_id: str
    context_id: str

    decision_at: str

    action: str

    reasons: tuple[
        str,
        ...,
    ]

    missing_required_features: tuple[
        str,
        ...,
    ]

    independent_market_sample_contribution: int

    correlated_strategy_decision_contribution: int

    production_authority: bool


@dataclass(
    frozen=True
)
class OpportunityEvaluationBatch:
    schema_version: str

    batch_id: str

    opportunity_id: str
    correlation_group_id: str
    context_id: str

    decision_at: str

    candidate_evaluations: tuple[
        CandidateEvaluation,
        ...,
    ]

    independent_market_sample_count: int

    candidate_decision_count: int

    correlated_candidate_decision_count: int

    unique_ruleset_count: int


@dataclass(
    frozen=True
)
class CorrelatedEvidenceAccounting:
    schema_version: str

    independent_market_opportunities: int

    unique_candidate_evaluations: int

    correlated_candidate_decisions: int

    unique_rulesets: int

    enter_decisions: int
    wait_decisions: int
    reject_decisions: int

    duplicated_batch_inputs_ignored: int

    production_authority: bool


def _canonical_json(
    value: Any,
) -> str:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(
            ",",
            ":",
        ),
        ensure_ascii=False,
    )


def _stable_hash(
    namespace: str,
    value: Any,
) -> str:
    payload = (
        namespace
        + "|"
        + _canonical_json(value)
    )

    return hashlib.sha256(
        payload.encode("utf-8")
    ).hexdigest()


def _normalize_timestamp(
    value: str,
) -> str:
    if not isinstance(
        value,
        str,
    ):
        raise TypeError(
            "Timestamp must be a string."
        )

    candidate = value.strip()

    if candidate.endswith("Z"):
        candidate = (
            candidate[:-1]
            + "+00:00"
        )

    parsed = datetime.fromisoformat(
        candidate
    )

    if parsed.tzinfo is None:
        raise ValueError(
            "Decision timestamp must be timezone-aware."
        )

    normalized = parsed.astimezone(
        timezone.utc
    )

    return (
        normalized.isoformat()
        .replace(
            "+00:00",
            "Z",
        )
    )


def _optional_float(
    value: Any,
) -> float | None:
    if value is None:
        return None

    if isinstance(
        value,
        bool,
    ):
        raise TypeError(
            "Boolean cannot be used as float."
        )

    return float(value)


def _optional_int(
    value: Any,
) -> int | None:
    if value is None:
        return None

    if isinstance(
        value,
        bool,
    ):
        raise TypeError(
            "Boolean cannot be used as integer."
        )

    return int(value)


def _optional_bool(
    value: Any,
) -> bool | None:
    if value is None:
        return None

    if isinstance(
        value,
        bool,
    ):
        return value

    raise TypeError(
        "Boolean feature must be bool or None."
    )


def _optional_text(
    value: Any,
) -> str | None:
    if value is None:
        return None

    text = str(value).strip()

    if not text:
        return None

    return text


def _validate_feature_mapping(
    values: Mapping[
        str,
        Any,
    ],
) -> None:
    for key in values:
        normalized = (
            str(key)
            .strip()
            .lower()
        )

        if normalized in BLOCKED_DECISION_FEATURES:
            raise ValueError(
                "Outcome/future feature cannot "
                "enter candidate evaluation: "
                f"{key}"
            )


def build_feature_snapshot(
    *,
    opportunity_id: str,
    correlation_group_id: str,
    context_id: str,
    decision_at: str,
    base_score: float | None = None,
    confirmation_count: int | None = None,
    breakout: bool | None = None,
    pullback: bool | None = None,
    buy_pressure: float | None = None,
    confirmation_quality: float | None = None,
    momentum_acceleration: bool | None = None,
    buy_pressure_5m: float | None = None,
    price_change_5m_pct: float | None = None,
    price_change_1m_pct: float | None = None,
    liquidity_usd: float | None = None,
    liquidity_stable: bool | None = None,
    liquidity_deteriorating: bool | None = None,
    liquidity_quality_score: float | None = None,
    risk_grade: str | None = None,
    risk_score: float | None = None,
    regime: str | None = None,
    setup_quality: float | None = None,
    same_regime_open_positions: int | None = None,
    expected_slippage_pct: float | None = None,
    expected_round_trip_cost_pct: float | None = None,
    expected_latency_ms: int | None = None,
    expected_after_cost_edge_pct: float | None = None,
    volume_velocity_ratio_m5_vs_h1: float | None = None,
    token_age_minutes: float | None = None,
    transactions_24h: int | None = None,
) -> CandidateFeatureSnapshot:
    if not opportunity_id:
        raise ValueError(
            "opportunity_id is required."
        )

    if not correlation_group_id:
        raise ValueError(
            "correlation_group_id is required."
        )

    if not context_id:
        raise ValueError(
            "context_id is required."
        )

    return CandidateFeatureSnapshot(
        schema_version=(
            FEATURE_SNAPSHOT_SCHEMA_VERSION
        ),

        opportunity_id=(
            str(opportunity_id)
        ),

        correlation_group_id=(
            str(correlation_group_id)
        ),

        context_id=(
            str(context_id)
        ),

        decision_at=(
            _normalize_timestamp(
                decision_at
            )
        ),

        base_score=(
            _optional_float(
                base_score
            )
        ),

        confirmation_count=(
            _optional_int(
                confirmation_count
            )
        ),

        breakout=(
            _optional_bool(
                breakout
            )
        ),

        pullback=(
            _optional_bool(
                pullback
            )
        ),

        buy_pressure=(
            _optional_float(
                buy_pressure
            )
        ),

        confirmation_quality=_optional_float(confirmation_quality),

        momentum_acceleration=(
            _optional_bool(
                momentum_acceleration
            )
        ),

        buy_pressure_5m=_optional_float(buy_pressure_5m),
        price_change_5m_pct=_optional_float(price_change_5m_pct),
        price_change_1m_pct=_optional_float(price_change_1m_pct),

        liquidity_usd=(
            _optional_float(
                liquidity_usd
            )
        ),

        liquidity_stable=(
            _optional_bool(
                liquidity_stable
            )
        ),

        liquidity_deteriorating=(
            _optional_bool(
                liquidity_deteriorating
            )
        ),

        liquidity_quality_score=_optional_float(liquidity_quality_score),

        risk_grade=(
            _optional_text(
                risk_grade
            )
        ),

        risk_score=_optional_float(risk_score),

        regime=(
            _optional_text(
                regime
            )
        ),

        setup_quality=(
            _optional_float(
                setup_quality
            )
        ),

        same_regime_open_positions=_optional_int(same_regime_open_positions),

        expected_slippage_pct=(
            _optional_float(
                expected_slippage_pct
            )
        ),

        expected_round_trip_cost_pct=_optional_float(expected_round_trip_cost_pct),

        expected_latency_ms=(
            _optional_int(
                expected_latency_ms
            )
        ),

        expected_after_cost_edge_pct=(
            _optional_float(
                expected_after_cost_edge_pct
            )
        ),
        volume_velocity_ratio_m5_vs_h1=_optional_float(volume_velocity_ratio_m5_vs_h1),
        token_age_minutes=_optional_float(token_age_minutes),
        transactions_24h=_optional_int(transactions_24h),
    )


def build_feature_snapshot_from_mapping(
    values: Mapping[
        str,
        Any,
    ],
) -> CandidateFeatureSnapshot:
    _validate_feature_mapping(
        values
    )

    allowed = {
        "opportunity_id",
        "correlation_group_id",
        "context_id",
        "decision_at",
        "base_score",
        "confirmation_count",
        "breakout",
        "pullback",
        "buy_pressure",
        "confirmation_quality",
        "momentum_acceleration",
        "buy_pressure_5m",
        "price_change_5m_pct",
        "price_change_1m_pct",
        "liquidity_usd",
        "liquidity_stable",
        "liquidity_deteriorating",
        "liquidity_quality_score",
        "risk_grade",
        "risk_score",
        "regime",
        "setup_quality",
        "same_regime_open_positions",
        "expected_slippage_pct",
        "expected_round_trip_cost_pct",
        "expected_latency_ms",
        "expected_after_cost_edge_pct",
        "volume_velocity_ratio_m5_vs_h1",
        "token_age_minutes",
        "transactions_24h",
    }

    unknown = (
        set(values)
        - allowed
    )

    if unknown:
        raise ValueError(
            "Unknown candidate feature keys: "
            + ", ".join(
                sorted(
                    str(item)
                    for item
                    in unknown
                )
            )
        )

    return build_feature_snapshot(
        **dict(values)
    )


def feature_snapshot_fingerprint(
    snapshot: CandidateFeatureSnapshot,
) -> str:
    payload = {
        key: value
        for key, value
        in snapshot.__dict__.items()
    }

    return (
        "feature_snapshot_"
        + _stable_hash(
            "foundry-feature-snapshot",
            payload,
        )[:32]
    )


def _field(
    obj: Any,
    name: str,
    default: Any = None,
) -> Any:
    return getattr(
        obj,
        name,
        default,
    )


def _append_missing(
    missing: list[str],
    name: str,
) -> None:
    if name not in missing:
        missing.append(name)


def _append_reason(
    reasons: list[str],
    value: str,
) -> None:
    if value not in reasons:
        reasons.append(value)


def evaluate_candidate(
    candidate: ResearchCandidate,
    snapshot: CandidateFeatureSnapshot,
) -> CandidateEvaluation:
    genome = candidate.genome

    entry = genome.entry
    momentum = genome.momentum
    liquidity = genome.liquidity
    risk = genome.risk
    regime_genome = genome.regime
    sizing = genome.sizing
    portfolio = genome.portfolio
    execution = genome.execution

    reasons: list[str] = []
    missing: list[str] = []

    rejected = False

    score_threshold = float(
        _field(
            entry,
            "score_threshold",
            0.0,
        )
    )

    if snapshot.base_score is None:
        _append_missing(
            missing,
            "base_score",
        )
    elif (
        snapshot.base_score
        < score_threshold
    ):
        rejected = True

        _append_reason(
            reasons,
            "base_score_below_threshold",
        )

    minimum_confirmations = int(
        _field(
            entry,
            "min_confirmations",
            0,
        )
    )

    if minimum_confirmations > 0:
        if (
            snapshot.confirmation_count
            is None
        ):
            _append_missing(
                missing,
                "confirmation_count",
            )
        elif (
            snapshot.confirmation_count
            < minimum_confirmations
        ):
            rejected = True

            _append_reason(
                reasons,
                "insufficient_confirmations",
            )

    if bool(
        _field(
            entry,
            "require_breakout",
            False,
        )
    ):
        if snapshot.breakout is None:
            _append_missing(
                missing,
                "breakout",
            )
        elif snapshot.breakout is False:
            rejected = True

            _append_reason(
                reasons,
                "required_breakout_absent",
            )

    allow_pullback = bool(
        _field(
            entry,
            "allow_pullback",
            True,
        )
    )

    if (
        not allow_pullback
        and snapshot.pullback is True
    ):
        rejected = True

        _append_reason(
            reasons,
            "pullback_not_allowed",
        )

    minimum_buy_pressure = float(
        _field(
            entry,
            "min_buy_pressure",
            0.0,
        )
    )

    if minimum_buy_pressure > 0.0:
        if snapshot.buy_pressure is None:
            _append_missing(
                missing,
                "buy_pressure",
            )
        elif (
            snapshot.buy_pressure
            < minimum_buy_pressure
        ):
            rejected = True

            _append_reason(
                reasons,
                "buy_pressure_below_threshold",
            )

    minimum_volume_velocity = float(_field(entry, "min_volume_velocity_ratio", 0.0))
    if minimum_volume_velocity > 0.0:
        if snapshot.volume_velocity_ratio_m5_vs_h1 is None:
            _append_missing(missing, "volume_velocity_ratio_m5_vs_h1")
        elif snapshot.volume_velocity_ratio_m5_vs_h1 < minimum_volume_velocity:
            rejected = True
            _append_reason(reasons, "volume_velocity_below_threshold")

    minimum_transactions = int(_field(entry, "min_transactions_24h", 0))
    if minimum_transactions > 0:
        if snapshot.transactions_24h is None:
            _append_missing(missing, "transactions_24h")
        elif snapshot.transactions_24h < minimum_transactions:
            rejected = True
            _append_reason(reasons, "transactions_24h_below_threshold")

    minimum_token_age = float(_field(entry, "min_token_age_minutes", 0.0))
    maximum_token_age = float(_field(entry, "max_token_age_minutes", 1000000000.0))
    if minimum_token_age > 0.0 or maximum_token_age < 1000000000.0:
        if snapshot.token_age_minutes is None:
            _append_missing(missing, "token_age_minutes")
        elif snapshot.token_age_minutes < minimum_token_age:
            rejected = True
            _append_reason(reasons, "token_too_new")
        elif snapshot.token_age_minutes > maximum_token_age:
            rejected = True
            _append_reason(reasons, "token_too_old")

    minimum_confirmation_quality = float(_field(entry, "min_confirmation_quality", 0.0))
    if minimum_confirmation_quality > 0.0:
        if snapshot.confirmation_quality is None:
            _append_missing(missing, "confirmation_quality")
        elif snapshot.confirmation_quality < minimum_confirmation_quality:
            rejected = True
            _append_reason(reasons, "confirmation_quality_below_threshold")

    momentum_enabled = bool(
        _field(
            momentum,
            "enabled",
            False,
        )
    )

    if momentum_enabled:
        minimum_pressure_5m = float(_field(momentum, "min_buy_pressure_5m", 0.0))
        if minimum_pressure_5m > 0.0:
            if snapshot.buy_pressure_5m is None:
                _append_missing(missing, "buy_pressure_5m")
            elif snapshot.buy_pressure_5m < minimum_pressure_5m:
                rejected = True
                _append_reason(reasons, "buy_pressure_5m_below_threshold")

        minimum_change_5m = float(_field(momentum, "min_price_change_5m_pct", -100.0))
        if minimum_change_5m > -100.0:
            if snapshot.price_change_5m_pct is None:
                _append_missing(missing, "price_change_5m_pct")
            elif snapshot.price_change_5m_pct < minimum_change_5m:
                rejected = True
                _append_reason(reasons, "price_change_5m_below_threshold")

        maximum_change_1m = float(_field(momentum, "max_price_change_1m_pct", 1000.0))
        if maximum_change_1m < 1000.0:
            if snapshot.price_change_1m_pct is None:
                _append_missing(missing, "price_change_1m_pct")
            elif snapshot.price_change_1m_pct > maximum_change_1m:
                rejected = True
                _append_reason(reasons, "price_change_1m_above_chase_limit")

    require_acceleration = bool(
        _field(
            momentum,
            "require_acceleration",
            False,
        )
    )

    if (
        momentum_enabled
        and require_acceleration
    ):
        if (
            snapshot.momentum_acceleration
            is None
        ):
            _append_missing(
                missing,
                "momentum_acceleration",
            )
        elif (
            snapshot.momentum_acceleration
            is False
        ):
            rejected = True

            _append_reason(
                reasons,
                "momentum_acceleration_required",
            )

    minimum_liquidity_quality = float(_field(liquidity, "min_quality_score", 0.0))
    if minimum_liquidity_quality > 0.0:
        if snapshot.liquidity_quality_score is None:
            _append_missing(missing, "liquidity_quality_score")
        elif snapshot.liquidity_quality_score < minimum_liquidity_quality:
            rejected = True
            _append_reason(reasons, "liquidity_quality_below_threshold")

    require_stability = bool(
        _field(
            liquidity,
            "require_stability",
            False,
        )
    )

    if require_stability:
        if (
            snapshot.liquidity_stable
            is None
        ):
            _append_missing(
                missing,
                "liquidity_stable",
            )
        elif (
            snapshot.liquidity_stable
            is False
        ):
            rejected = True

            _append_reason(
                reasons,
                "liquidity_not_stable",
            )

    reject_deteriorating = bool(
        _field(
            liquidity,
            "reject_deteriorating",
            False,
        )
    )

    if reject_deteriorating:
        if (
            snapshot.liquidity_deteriorating
            is None
        ):
            _append_missing(
                missing,
                "liquidity_deteriorating",
            )
        elif (
            snapshot.liquidity_deteriorating
            is True
        ):
            rejected = True

            _append_reason(
                reasons,
                "liquidity_deteriorating",
            )

    maximum_risk_score = float(_field(risk, "max_risk_score", 100.0))
    if maximum_risk_score < 100.0:
        if snapshot.risk_score is None:
            _append_missing(missing, "risk_score")
        elif snapshot.risk_score > maximum_risk_score:
            rejected = True
            _append_reason(reasons, "risk_score_above_threshold")

    allowed_risk_grades = tuple(
        _field(
            risk,
            "allowed_grades",
            (),
        )
        or ()
    )

    missing_risk_behavior = str(
        _field(
            risk,
            "missing_data_behavior",
            "WAIT",
        )
    ).upper()

    if allowed_risk_grades:
        if snapshot.risk_grade is None:
            if (
                missing_risk_behavior
                == "REJECT"
            ):
                rejected = True

                _append_reason(
                    reasons,
                    "risk_data_missing_reject",
                )
            else:
                _append_missing(
                    missing,
                    "risk_grade",
                )
        elif (
            snapshot.risk_grade
            not in allowed_risk_grades
        ):
            rejected = True

            _append_reason(
                reasons,
                "risk_grade_not_allowed",
            )

    allowed_regimes = tuple(
        _field(
            regime_genome,
            "allowed_regimes",
            (),
        )
        or _field(
            regime_genome,
            "trade_regimes",
            (),
        )
        or ()
    )

    if allowed_regimes:
        normalized_allowed = {
            str(item)
            for item
            in allowed_regimes
        }

        if snapshot.regime is None:
            _append_missing(
                missing,
                "regime",
            )
        elif (
            "ALL"
            not in normalized_allowed
            and snapshot.regime
            not in normalized_allowed
        ):
            rejected = True

            _append_reason(
                reasons,
                "regime_not_allowed",
            )

    minimum_setup_quality = float(_field(sizing, "min_setup_quality_score", 0.0))
    if minimum_setup_quality > 0.0:
        if snapshot.setup_quality is None:
            _append_missing(missing, "setup_quality")
        elif snapshot.setup_quality < minimum_setup_quality:
            rejected = True
            _append_reason(reasons, "setup_quality_below_threshold")

    maximum_same_regime = int(_field(portfolio, "max_same_regime_positions", 0))
    if maximum_same_regime > 0:
        if snapshot.same_regime_open_positions is None:
            _append_missing(missing, "same_regime_open_positions")
        elif snapshot.same_regime_open_positions >= maximum_same_regime:
            rejected = True
            _append_reason(reasons, "same_regime_position_cap_reached")

    minimum_liquidity = _field(
        execution,
        "min_liquidity_usd",
        None,
    )

    if (
        minimum_liquidity
        is not None
        and float(
            minimum_liquidity
        ) > 0.0
    ):
        if snapshot.liquidity_usd is None:
            _append_missing(
                missing,
                "liquidity_usd",
            )
        elif (
            snapshot.liquidity_usd
            < float(
                minimum_liquidity
            )
        ):
            rejected = True

            _append_reason(
                reasons,
                "execution_liquidity_too_low",
            )

    max_slippage = _field(
        execution,
        "max_slippage_pct",
        None,
    )

    if max_slippage is not None:
        if (
            snapshot.expected_slippage_pct
            is None
        ):
            _append_missing(
                missing,
                "expected_slippage_pct",
            )
        elif (
            snapshot.expected_slippage_pct
            > float(
                max_slippage
            )
        ):
            rejected = True

            _append_reason(
                reasons,
                "expected_slippage_too_high",
            )

    max_latency = _field(
        execution,
        "max_latency_ms",
        None,
    )

    if max_latency is not None:
        if (
            snapshot.expected_latency_ms
            is None
        ):
            _append_missing(
                missing,
                "expected_latency_ms",
            )
        elif (
            snapshot.expected_latency_ms
            > int(
                max_latency
            )
        ):
            rejected = True

            _append_reason(
                reasons,
                "expected_latency_too_high",
            )

    maximum_round_trip_cost = float(_field(execution, "max_expected_round_trip_cost_pct", 1.0))
    if maximum_round_trip_cost < 1.0:
        if snapshot.expected_round_trip_cost_pct is None:
            _append_missing(missing, "expected_round_trip_cost_pct")
        elif snapshot.expected_round_trip_cost_pct > maximum_round_trip_cost:
            rejected = True
            _append_reason(reasons, "expected_round_trip_cost_too_high")

    minimum_edge_to_cost_ratio = float(
        _field(
            execution,
            "min_edge_to_cost_ratio",
            0.0,
        )
    )

    if minimum_edge_to_cost_ratio > 0.0:
        if snapshot.expected_round_trip_cost_pct is None:
            _append_missing(missing, "expected_round_trip_cost_pct")
        elif snapshot.expected_after_cost_edge_pct is None:
            _append_missing(missing, "expected_after_cost_edge_pct")
        elif snapshot.expected_round_trip_cost_pct <= 0.0:
            if snapshot.expected_after_cost_edge_pct < 0.0:
                rejected = True
                _append_reason(reasons, "edge_to_cost_ratio_below_threshold")
        elif (
            snapshot.expected_after_cost_edge_pct
            / snapshot.expected_round_trip_cost_pct
            < minimum_edge_to_cost_ratio
        ):
            rejected = True
            _append_reason(reasons, "edge_to_cost_ratio_below_threshold")

    minimum_after_cost_edge = float(
        _field(
            execution,
            "min_after_cost_edge_pct",
            0.0,
        )
    )

    if minimum_after_cost_edge > 0.0:
        if (
            snapshot.expected_after_cost_edge_pct
            is None
        ):
            _append_missing(
                missing,
                "expected_after_cost_edge_pct",
            )
        elif (
            snapshot.expected_after_cost_edge_pct
            < minimum_after_cost_edge
        ):
            rejected = True

            _append_reason(
                reasons,
                "after_cost_edge_below_threshold",
            )

    if rejected:
        action = CandidateAction.REJECT.value
    elif missing:
        action = CandidateAction.WAIT.value
    else:
        action = CandidateAction.ENTER.value

        _append_reason(
            reasons,
            "all_candidate_entry_gates_passed",
        )

    reasons_tuple = tuple(
        sorted(
            reasons
        )
    )

    missing_tuple = tuple(
        sorted(
            missing
        )
    )

    evaluation_identity = {
        "candidate_id":
            candidate.candidate_id,

        "ruleset_fingerprint":
            candidate.genome_fingerprint,

        "opportunity_id":
            snapshot.opportunity_id,

        "correlation_group_id":
            snapshot.correlation_group_id,

        "context_id":
            snapshot.context_id,

        "decision_at":
            snapshot.decision_at,

        "action":
            action,

        "reasons":
            reasons_tuple,

        "missing_required_features":
            missing_tuple,

        "feature_snapshot_fingerprint":
            feature_snapshot_fingerprint(
                snapshot
            ),
    }

    evaluation_id = (
        "candidate_evaluation_"
        + _stable_hash(
            "foundry-candidate-evaluation",
            evaluation_identity,
        )[:32]
    )

    return CandidateEvaluation(
        schema_version=(
            EVALUATION_SCHEMA_VERSION
        ),

        evaluation_id=(
            evaluation_id
        ),

        candidate_id=(
            candidate.candidate_id
        ),

        strategy_id=(
            candidate.genome.strategy_id
        ),

        family=(
            candidate.family
        ),

        generation=(
            candidate.generation
        ),

        slot=(
            candidate.slot
        ),

        ruleset_fingerprint=(
            candidate.genome_fingerprint
        ),

        opportunity_id=(
            snapshot.opportunity_id
        ),

        correlation_group_id=(
            snapshot.correlation_group_id
        ),

        context_id=(
            snapshot.context_id
        ),

        decision_at=(
            snapshot.decision_at
        ),

        action=(
            action
        ),

        reasons=(
            reasons_tuple
        ),

        missing_required_features=(
            missing_tuple
        ),

        independent_market_sample_contribution=0,

        correlated_strategy_decision_contribution=1,

        production_authority=False,
    )


def validate_evaluation_batch(
    batch: OpportunityEvaluationBatch,
) -> tuple[
    str,
    ...,
]:
    errors: list[str] = []

    if (
        batch.schema_version
        != BATCH_SCHEMA_VERSION
    ):
        errors.append(
            "unsupported_batch_schema"
        )

    if (
        batch.independent_market_sample_count
        != 1
    ):
        errors.append(
            "batch_must_contribute_exactly_one_independent_opportunity"
        )

    if (
        batch.candidate_decision_count
        != len(
            batch.candidate_evaluations
        )
    ):
        errors.append(
            "candidate_decision_count_mismatch"
        )

    if (
        batch.correlated_candidate_decision_count
        != len(
            batch.candidate_evaluations
        )
    ):
        errors.append(
            "correlated_decision_count_mismatch"
        )

    fingerprints = {
        item.ruleset_fingerprint
        for item
        in batch.candidate_evaluations
    }

    if (
        batch.unique_ruleset_count
        != len(
            fingerprints
        )
    ):
        errors.append(
            "unique_ruleset_count_mismatch"
        )

    evaluation_ids: set[str] = set()

    for evaluation in (
        batch.candidate_evaluations
    ):
        if (
            evaluation.opportunity_id
            != batch.opportunity_id
        ):
            errors.append(
                "mixed_opportunity_ids"
            )

        if (
            evaluation.correlation_group_id
            != batch.correlation_group_id
        ):
            errors.append(
                "mixed_correlation_groups"
            )

        if (
            evaluation.context_id
            != batch.context_id
        ):
            errors.append(
                "mixed_context_ids"
            )

        if (
            evaluation.independent_market_sample_contribution
            != 0
        ):
            errors.append(
                "candidate_decision_claimed_independent_sample"
            )

        if (
            evaluation.correlated_strategy_decision_contribution
            != 1
        ):
            errors.append(
                "candidate_correlation_contribution_invalid"
            )

        if evaluation.production_authority:
            errors.append(
                "candidate_evaluation_has_production_authority"
            )

        if (
            evaluation.evaluation_id
            in evaluation_ids
        ):
            errors.append(
                "duplicate_evaluation_id"
            )

        evaluation_ids.add(
            evaluation.evaluation_id
        )

    return tuple(
        sorted(
            set(errors)
        )
    )


def evaluate_swarm_on_opportunity(
    plan: ResearchSwarmPlan,
    snapshot: CandidateFeatureSnapshot,
) -> OpportunityEvaluationBatch:
    evaluations = tuple(
        evaluate_candidate(
            candidate,
            snapshot,
        )
        for candidate
        in plan.candidates
    )

    fingerprints = {
        item.ruleset_fingerprint
        for item
        in evaluations
    }

    batch_identity = {
        "opportunity_id":
            snapshot.opportunity_id,

        "correlation_group_id":
            snapshot.correlation_group_id,

        "context_id":
            snapshot.context_id,

        "decision_at":
            snapshot.decision_at,

        "evaluation_ids":
            sorted(
                item.evaluation_id
                for item
                in evaluations
            ),
    }

    batch = OpportunityEvaluationBatch(
        schema_version=(
            BATCH_SCHEMA_VERSION
        ),

        batch_id=(
            "opportunity_evaluation_batch_"
            + _stable_hash(
                "foundry-opportunity-evaluation-batch",
                batch_identity,
            )[:32]
        ),

        opportunity_id=(
            snapshot.opportunity_id
        ),

        correlation_group_id=(
            snapshot.correlation_group_id
        ),

        context_id=(
            snapshot.context_id
        ),

        decision_at=(
            snapshot.decision_at
        ),

        candidate_evaluations=(
            evaluations
        ),

        independent_market_sample_count=1,

        candidate_decision_count=(
            len(evaluations)
        ),

        correlated_candidate_decision_count=(
            len(evaluations)
        ),

        unique_ruleset_count=(
            len(fingerprints)
        ),
    )

    errors = validate_evaluation_batch(
        batch
    )

    if errors:
        raise ValueError(
            "Invalid Opportunity evaluation batch: "
            + ", ".join(errors)
        )

    return batch


def build_correlated_evidence_accounting(
    batches: Iterable[
        OpportunityEvaluationBatch
    ],
) -> CorrelatedEvidenceAccounting:
    batches_tuple = tuple(
        batches
    )

    opportunity_contexts: dict[
        str,
        tuple[
            str,
            str,
        ],
    ] = {}

    unique_batch_ids: set[str] = set()

    unique_evaluations: dict[
        str,
        CandidateEvaluation,
    ] = {}

    duplicated_batch_inputs = 0

    for batch in batches_tuple:
        errors = validate_evaluation_batch(
            batch
        )

        if errors:
            raise ValueError(
                "Invalid batch in accounting: "
                + ", ".join(errors)
            )

        expected_context = (
            batch.correlation_group_id,
            batch.context_id,
        )

        existing_context = (
            opportunity_contexts.get(
                batch.opportunity_id
            )
        )

        if (
            existing_context is not None
            and existing_context
            != expected_context
        ):
            raise ValueError(
                "Same Opportunity was supplied "
                "with conflicting canonical context."
            )

        opportunity_contexts[
            batch.opportunity_id
        ] = expected_context

        if (
            batch.batch_id
            in unique_batch_ids
        ):
            duplicated_batch_inputs += 1

        unique_batch_ids.add(
            batch.batch_id
        )

        for evaluation in (
            batch.candidate_evaluations
        ):
            existing = (
                unique_evaluations.get(
                    evaluation.evaluation_id
                )
            )

            if (
                existing is not None
                and existing != evaluation
            ):
                raise ValueError(
                    "Evaluation identity collision."
                )

            unique_evaluations[
                evaluation.evaluation_id
            ] = evaluation

    evaluations = tuple(
        unique_evaluations.values()
    )

    unique_rulesets = {
        item.ruleset_fingerprint
        for item
        in evaluations
    }

    enter_count = sum(
        item.action
        == CandidateAction.ENTER.value
        for item
        in evaluations
    )

    wait_count = sum(
        item.action
        == CandidateAction.WAIT.value
        for item
        in evaluations
    )

    reject_count = sum(
        item.action
        == CandidateAction.REJECT.value
        for item
        in evaluations
    )

    return CorrelatedEvidenceAccounting(
        schema_version=(
            ACCOUNTING_SCHEMA_VERSION
        ),

        independent_market_opportunities=(
            len(
                opportunity_contexts
            )
        ),

        unique_candidate_evaluations=(
            len(
                evaluations
            )
        ),

        correlated_candidate_decisions=(
            len(
                evaluations
            )
        ),

        unique_rulesets=(
            len(
                unique_rulesets
            )
        ),

        enter_decisions=(
            enter_count
        ),

        wait_decisions=(
            wait_count
        ),

        reject_decisions=(
            reject_count
        ),

        duplicated_batch_inputs_ignored=(
            duplicated_batch_inputs
        ),

        production_authority=False,
    )


def evaluation_engine_manifest(
) -> dict[
    str,
    Any,
]:
    return {
        "engine_version":
            EVALUATION_ENGINE_VERSION,

        "schemas": {
            "feature_snapshot":
                FEATURE_SNAPSHOT_SCHEMA_VERSION,

            "candidate_evaluation":
                EVALUATION_SCHEMA_VERSION,

            "opportunity_batch":
                BATCH_SCHEMA_VERSION,

            "correlated_accounting":
                ACCOUNTING_SCHEMA_VERSION,
        },

        "decision_actions": [
            CandidateAction.ENTER.value,
            CandidateAction.WAIT.value,
            CandidateAction.REJECT.value,
        ],

        "evidence_rules": {
            "one_canonical_opportunity_is_one_independent_sample":
                True,

            "candidate_decisions_are_correlated":
                True,

            "candidate_decisions_contribute_zero_independent_samples":
                True,

            "duplicate_batch_inputs_do_not_inflate_evaluation_count":
                True,

            "conflicting_context_for_same_opportunity_is_blocked":
                True,

            "fixed_trailing_hybrid_share_underlying_opportunity":
                True,

            "outcome_features_forbidden_at_decision_time":
                True,

            "missing_features_are_not_invented":
                True,

            "missing_required_features_produce_wait_unless_policy_rejects":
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
    }
