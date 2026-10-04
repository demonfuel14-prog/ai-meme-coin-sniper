from __future__ import annotations

from dataclasses import dataclass, asdict
from math import sqrt
from statistics import pstdev
from typing import Any, Iterable, Mapping, Sequence

PERFORMANCE_RANKING_VERSION = "phase24_foundry_performance_ranking_v1"
RANKING_POLICY_VERSION = "phase24_profitability_first_ranking_v1"
DEFAULT_MIN_INDEPENDENT_OPPORTUNITIES = 30
DEFAULT_MIN_EXECUTED_TRADES = 20
DEFAULT_MIN_PROFIT_FACTOR = 1.0
DEFAULT_MIN_EXPECTANCY_USD = 0.0
DEFAULT_MAX_DRAWDOWN_PCT = 30.0
AUTOMATIC_PRODUCTION_PROMOTION = False
CHAMPION_MUTATION_AUTHORITY = False
PAPER_HISTORY_MUTATION_AUTHORITY = False
WALLET_AUTHORITY = False
REAL_MONEY_EXECUTION_AUTHORITY = False


def _get(obj: Any, *names: str, default: Any = None) -> Any:
    """Return the first populated alias instead of letting None mask fallbacks."""
    for name in names:
        if isinstance(obj, Mapping) and name in obj:
            value = obj[name]
            if value is not None:
                return value
        if hasattr(obj, name):
            value = getattr(obj, name)
            if value is not None:
                return value
    return default


def _float(value: Any, default: float | None = None) -> float | None:
    if value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _text(value: Any, default: str = "") -> str:
    if value is None:
        return default
    return str(value)


@dataclass(frozen=True)
class RankingConfig:
    min_independent_opportunities: int = DEFAULT_MIN_INDEPENDENT_OPPORTUNITIES
    min_executed_trades: int = DEFAULT_MIN_EXECUTED_TRADES
    min_profit_factor: float = DEFAULT_MIN_PROFIT_FACTOR
    min_expectancy_usd: float = DEFAULT_MIN_EXPECTANCY_USD
    max_drawdown_pct: float = DEFAULT_MAX_DRAWDOWN_PCT

    def validate(self) -> None:
        if self.min_independent_opportunities < 1:
            raise ValueError("min_independent_opportunities must be >= 1")
        if self.min_executed_trades < 1:
            raise ValueError("min_executed_trades must be >= 1")
        if self.min_profit_factor < 0:
            raise ValueError("min_profit_factor must be >= 0")
        if self.max_drawdown_pct < 0:
            raise ValueError("max_drawdown_pct must be >= 0")


@dataclass(frozen=True)
class PerformanceObservation:
    strategy_id: str
    opportunity_id: str
    outcome_id: str
    decision: str
    executed: bool
    net_pnl_usd: float | None
    return_pct: float | None
    fees_usd: float
    correlation_group_id: str | None = None


@dataclass(frozen=True)
class StrategyPerformance:
    strategy_id: str
    independent_opportunities: int
    correlated_outcomes: int
    executed_trades: int
    wins: int
    losses: int
    breakeven: int
    win_rate_pct: float
    total_net_pnl_usd: float
    expectancy_usd: float
    gross_profit_usd: float
    gross_loss_usd: float
    profit_factor: float | None
    mean_return_pct: float | None
    return_volatility_pct: float | None
    max_drawdown_usd: float
    max_drawdown_pct: float
    positive_period_fraction: float
    consistency_score: float
    eligible_for_ranking: bool
    gate_failures: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PairedComparison:
    strategy_a: str
    strategy_b: str
    shared_opportunities: int
    a_wins: int
    b_wins: int
    ties: int
    mean_pnl_delta_usd: float
    total_pnl_delta_usd: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def normalize_outcome(outcome: Any, *, strategy_id: str | None = None) -> PerformanceObservation:
    sid = strategy_id or _text(
        _get(outcome, "strategy_id", "candidate_id", "genome_id", "ruleset_id"),
        "unknown_strategy",
    )
    opportunity_id = _text(
        _get(outcome, "opportunity_id", "canonical_opportunity_id"),
        "",
    )
    if not opportunity_id:
        raise ValueError("outcome is missing canonical opportunity_id")

    outcome_id = _text(
        _get(outcome, "outcome_id", "counterfactual_outcome_id", "evaluation_id"),
        f"{sid}:{opportunity_id}",
    )
    raw_decision = _get(outcome, "decision", "action")
    if raw_decision is None:
        status = _text(_get(outcome, "status"), "").lower()
        exit_reason = _text(_get(outcome, "exit_reason"), "").upper()
        if status == "not_entered" and exit_reason in {"WAIT", "REJECT"}:
            decision = exit_reason
        else:
            decision = "ENTER"
    else:
        decision = _text(raw_decision, "ENTER").upper()

    raw_executed = _get(outcome, "executed", "trade_executed", "filled")
    if raw_executed is None:
        executed = (
            decision == "ENTER"
            and _text(_get(outcome, "status"), "").lower() != "not_entered"
            and _get(
                outcome,
                "realized_pnl_usd",
                "net_pnl_usd",
                "pnl_usd",
                "after_fee_pnl_usd",
            ) is not None
        )
    else:
        executed = bool(raw_executed) and decision == "ENTER"

    pnl = _float(
        _get(
            outcome,
            "net_pnl_usd",
            "after_fee_pnl_usd",
            "realized_pnl_usd",
            "pnl_usd",
        )
    )
    if not executed:
        pnl = None

    return_pct = _float(
        _get(
            outcome,
            "return_pct",
            "realized_return_pct",
            "realized_pnl_pct",
            "net_return_pct",
            "pnl_pct",
        )
    )
    if not executed:
        return_pct = None

    fees = _float(
        _get(outcome, "total_fees_usd", "fees_usd", "execution_cost_usd"),
        0.0,
    ) or 0.0

    correlation_group_id = _get(outcome, "correlation_group_id")
    return PerformanceObservation(
        strategy_id=sid,
        opportunity_id=opportunity_id,
        outcome_id=outcome_id,
        decision=decision,
        executed=executed,
        net_pnl_usd=pnl,
        return_pct=return_pct,
        fees_usd=fees,
        correlation_group_id=(
            None if correlation_group_id is None else str(correlation_group_id)
        ),
    )


def _dedupe_outcomes(observations: Iterable[PerformanceObservation]) -> list[PerformanceObservation]:
    seen: dict[str, PerformanceObservation] = {}
    for obs in observations:
        prior = seen.get(obs.outcome_id)
        if prior is not None and prior != obs:
            raise ValueError(f"conflicting duplicate outcome_id: {obs.outcome_id}")
        seen[obs.outcome_id] = obs
    return list(seen.values())


def _max_drawdown(pnls: Sequence[float]) -> tuple[float, float]:
    equity = 0.0
    peak = 0.0
    max_dd = 0.0
    peak_scale = 0.0
    max_dd_pct = 0.0
    for pnl in pnls:
        equity += pnl
        if equity > peak:
            peak = equity
        drawdown = peak - equity
        if drawdown > max_dd:
            max_dd = drawdown
        scale = max(abs(peak), 100.0)
        dd_pct = drawdown / scale * 100.0
        if dd_pct > max_dd_pct:
            max_dd_pct = dd_pct
        peak_scale = max(peak_scale, scale)
    return max_dd, max_dd_pct


def calculate_strategy_performance(
    outcomes: Iterable[Any],
    *,
    strategy_id: str | None = None,
    config: RankingConfig | None = None,
) -> StrategyPerformance:
    cfg = config or RankingConfig()
    cfg.validate()
    normalized = _dedupe_outcomes(
        normalize_outcome(item, strategy_id=strategy_id) for item in outcomes
    )
    if not normalized:
        raise ValueError("at least one outcome is required")

    strategy_ids = {item.strategy_id for item in normalized}
    if len(strategy_ids) != 1:
        raise ValueError("calculate_strategy_performance requires one strategy at a time")
    sid = next(iter(strategy_ids))

    independent_opportunities = len({item.opportunity_id for item in normalized})
    trades = [item for item in normalized if item.executed and item.net_pnl_usd is not None]
    pnls = [float(item.net_pnl_usd) for item in trades]
    returns = [float(item.return_pct) for item in trades if item.return_pct is not None]

    wins = sum(p > 0 for p in pnls)
    losses = sum(p < 0 for p in pnls)
    breakeven = sum(p == 0 for p in pnls)
    total = sum(pnls)
    expectancy = total / len(pnls) if pnls else 0.0
    gross_profit = sum(p for p in pnls if p > 0)
    gross_loss = -sum(p for p in pnls if p < 0)
    if gross_loss > 0:
        profit_factor: float | None = gross_profit / gross_loss
    elif gross_profit > 0:
        profit_factor = float("inf")
    else:
        profit_factor = None

    decided_trades = wins + losses
    # Breakeven outcomes are neutral and do not belong in the win-rate
    # denominator. Win rate measures wins among decided (win/loss) trades.
    win_rate = wins / decided_trades * 100.0 if decided_trades else 0.0
    mean_return = sum(returns) / len(returns) if returns else None
    volatility = pstdev(returns) if len(returns) > 1 else (0.0 if returns else None)
    max_dd_usd, max_dd_pct = _max_drawdown(pnls)

    if pnls:
        chunk_size = max(1, int(sqrt(len(pnls))))
        chunks = [pnls[i:i + chunk_size] for i in range(0, len(pnls), chunk_size)]
        positive_fraction = sum(sum(chunk) > 0 for chunk in chunks) / len(chunks)
    else:
        positive_fraction = 0.0

    volatility_penalty = 0.0 if volatility is None else min(volatility / 100.0, 1.0)
    drawdown_penalty = min(max_dd_pct / 100.0, 1.0)
    consistency = max(
        0.0,
        min(1.0, positive_fraction * (1.0 - 0.5 * volatility_penalty) * (1.0 - 0.5 * drawdown_penalty)),
    )

    failures: list[str] = []
    if independent_opportunities < cfg.min_independent_opportunities:
        failures.append("insufficient_independent_opportunities")
    if len(trades) < cfg.min_executed_trades:
        failures.append("insufficient_executed_trades")
    if expectancy <= cfg.min_expectancy_usd:
        failures.append("non_positive_after_fee_expectancy")
    if profit_factor is None or profit_factor < cfg.min_profit_factor:
        failures.append("profit_factor_below_floor")
    if max_dd_pct > cfg.max_drawdown_pct:
        failures.append("drawdown_above_ceiling")

    return StrategyPerformance(
        strategy_id=sid,
        independent_opportunities=independent_opportunities,
        correlated_outcomes=len(normalized),
        executed_trades=len(trades),
        wins=wins,
        losses=losses,
        breakeven=breakeven,
        win_rate_pct=win_rate,
        total_net_pnl_usd=total,
        expectancy_usd=expectancy,
        gross_profit_usd=gross_profit,
        gross_loss_usd=gross_loss,
        profit_factor=profit_factor,
        mean_return_pct=mean_return,
        return_volatility_pct=volatility,
        max_drawdown_usd=max_dd_usd,
        max_drawdown_pct=max_dd_pct,
        positive_period_fraction=positive_fraction,
        consistency_score=consistency,
        eligible_for_ranking=not failures,
        gate_failures=tuple(failures),
    )


def profitability_first_key(perf: StrategyPerformance) -> tuple[Any, ...]:
    pf = perf.profit_factor
    pf_value = 1_000_000.0 if pf == float("inf") else (pf if pf is not None else -1.0)
    return (
        1 if perf.eligible_for_ranking else 0,
        1 if perf.expectancy_usd > 0 else 0,
        perf.expectancy_usd,
        pf_value,
        perf.total_net_pnl_usd,
        -perf.max_drawdown_pct,
        perf.consistency_score,
        -float(perf.return_volatility_pct or 0.0),
        perf.independent_opportunities,
        perf.executed_trades,
        perf.win_rate_pct,
        perf.strategy_id,
    )


def rank_strategies(
    performances: Iterable[StrategyPerformance],
) -> list[StrategyPerformance]:
    return sorted(performances, key=profitability_first_key, reverse=True)


def compare_paired_outcomes(
    outcomes_a: Iterable[Any],
    outcomes_b: Iterable[Any],
    *,
    strategy_a: str | None = None,
    strategy_b: str | None = None,
) -> PairedComparison:
    a = _dedupe_outcomes(normalize_outcome(x, strategy_id=strategy_a) for x in outcomes_a)
    b = _dedupe_outcomes(normalize_outcome(x, strategy_id=strategy_b) for x in outcomes_b)
    if not a or not b:
        raise ValueError("both strategies require outcomes")
    a_id = a[0].strategy_id
    b_id = b[0].strategy_id
    a_by_opp = {x.opportunity_id: x for x in a if x.executed and x.net_pnl_usd is not None}
    b_by_opp = {x.opportunity_id: x for x in b if x.executed and x.net_pnl_usd is not None}
    shared = sorted(set(a_by_opp) & set(b_by_opp))
    deltas = [float(a_by_opp[o].net_pnl_usd) - float(b_by_opp[o].net_pnl_usd) for o in shared]
    return PairedComparison(
        strategy_a=a_id,
        strategy_b=b_id,
        shared_opportunities=len(shared),
        a_wins=sum(d > 0 for d in deltas),
        b_wins=sum(d < 0 for d in deltas),
        ties=sum(d == 0 for d in deltas),
        mean_pnl_delta_usd=(sum(deltas) / len(deltas) if deltas else 0.0),
        total_pnl_delta_usd=sum(deltas),
    )


def ranking_manifest() -> dict[str, Any]:
    return {
        "version": PERFORMANCE_RANKING_VERSION,
        "ranking_policy_version": RANKING_POLICY_VERSION,
        "profitability_first": True,
        "after_fee_expectancy_primary": True,
        "profit_factor_included": True,
        "drawdown_included": True,
        "consistency_included": True,
        "win_rate_is_not_primary": True,
        "correlated_outcomes_are_not_independent_samples": True,
        "independent_sample_unit": "canonical_opportunity_id",
        "paired_comparison_requires_shared_opportunities": True,
        "automatic_production_promotion": AUTOMATIC_PRODUCTION_PROMOTION,
        "champion_mutation_authority": CHAMPION_MUTATION_AUTHORITY,
        "paper_history_mutation_authority": PAPER_HISTORY_MUTATION_AUTHORITY,
        "wallet_authority": WALLET_AUTHORITY,
        "real_money_execution_authority": REAL_MONEY_EXECUTION_AUTHORITY,
    }
