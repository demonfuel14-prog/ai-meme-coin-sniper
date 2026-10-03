from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import json
import math
from typing import Any, Iterable, Mapping, Sequence

COUNTERFACTUAL_EXECUTION_VERSION = "phase24_foundry_counterfactual_execution_v1"
OUTCOME_SCHEMA_VERSION = "phase24_foundry_counterfactual_outcome_v1"

SUPPORTED_EXIT_ARCHITECTURES = (
    "fixed_tp_sl",
    "trailing_profit",
    "trailing_stop",
    "hybrid",
    "break_even",
    "partial_exit",
    "dynamic_exit",
    "momentum_exit",
    "liquidity_exit",
    "time_exit",
)

@dataclass(frozen=True)
class ExecutionAssumptions:
    trading_fee_rate: float = 0.003
    network_fee_usd: float = 0.01
    base_slippage_pct: float = 0.005
    max_slippage_pct: float = 0.05
    minimum_liquidity_usd: float = 5000.0
    max_liquidity_utilization: float = 0.02
    latency_ms: int = 250
    latency_adverse_move_pct_per_second: float = 0.001
    max_latency_move_pct: float = 0.03

    def __post_init__(self):
        if not 0 <= self.trading_fee_rate < 1:
            raise ValueError("trading_fee_rate must be in [0, 1)")
        if self.network_fee_usd < 0:
            raise ValueError("network_fee_usd cannot be negative")
        if not 0 <= self.base_slippage_pct <= self.max_slippage_pct < 1:
            raise ValueError("invalid slippage assumptions")
        if self.minimum_liquidity_usd <= 0:
            raise ValueError("minimum_liquidity_usd must be positive")
        if not 0 < self.max_liquidity_utilization <= 1:
            raise ValueError("max_liquidity_utilization must be in (0, 1]")
        if self.latency_ms < 0:
            raise ValueError("latency_ms cannot be negative")

@dataclass(frozen=True)
class ExitPlan:
    architecture: str
    stop_loss_pct: float = 0.10
    take_profit_pct: float = 0.20
    trailing_activation_pct: float = 0.08
    trailing_stop_activation_pct: float = 0.0
    trailing_distance_pct: float = 0.04
    break_even_activation_pct: float = 0.06
    partial_take_profit_pct: float = 0.10
    partial_fraction: float = 0.50
    time_limit_bars: int = 20
    momentum_exit_threshold: float = -0.02
    liquidity_exit_fraction: float = 0.60
    dynamic_tighten_after_pct: float = 0.10
    dynamic_stop_pct: float = 0.03

    def __post_init__(self):
        if self.architecture not in SUPPORTED_EXIT_ARCHITECTURES:
            raise ValueError(f"unsupported exit architecture: {self.architecture}")
        for name in (
            "stop_loss_pct", "take_profit_pct", "trailing_activation_pct",
            "trailing_stop_activation_pct", "trailing_distance_pct", "break_even_activation_pct",
            "partial_take_profit_pct", "dynamic_tighten_after_pct",
            "dynamic_stop_pct",
        ):
            value = float(getattr(self, name))
            if value < 0 or value >= 1:
                raise ValueError(f"{name} must be in [0, 1)")
        if not 0 < self.partial_fraction <= 1:
            raise ValueError("partial_fraction must be in (0, 1]")
        if self.time_limit_bars < 1:
            raise ValueError("time_limit_bars must be >= 1")
        if not 0 < self.liquidity_exit_fraction <= 1:
            raise ValueError("liquidity_exit_fraction must be in (0, 1]")

@dataclass(frozen=True)
class MarketBar:
    timestamp: str
    price: float
    liquidity_usd: float
    momentum: float | None = None

    def __post_init__(self):
        _parse_utc(self.timestamp)
        if self.price <= 0:
            raise ValueError("price must be positive")
        if self.liquidity_usd < 0:
            raise ValueError("liquidity_usd cannot be negative")

@dataclass(frozen=True)
class ExecutionFill:
    side: str
    market_price: float
    execution_price: float
    requested_usd: float
    filled_usd: float
    fill_ratio: float
    trading_fee_usd: float
    network_fee_usd: float
    slippage_pct: float
    latency_ms: int
    latency_move_pct: float
    partial_fill: bool
    rejected: bool
    rejection_reason: str | None

@dataclass(frozen=True)
class CounterfactualOutcome:
    schema_version: str
    outcome_id: str
    opportunity_id: str
    correlation_group_id: str
    evaluation_id: str
    strategy_id: str
    ruleset_fingerprint: str
    exit_architecture: str
    status: str
    exit_reason: str
    entry_timestamp: str
    exit_timestamp: str
    requested_position_usd: float
    entry_filled_usd: float
    gross_proceeds_usd: float
    total_fees_usd: float
    realized_pnl_usd: float
    realized_return_pct: float
    mfe_pct: float
    mae_pct: float
    bars_held: int
    partial_exit_count: int
    entry_fill: Mapping[str, Any]
    exit_fills: tuple[Mapping[str, Any], ...]
    path_fingerprint: str
    assumptions_fingerprint: str
    counterfactual: bool
    independent_market_observation: bool
    production_authority: bool

def _parse_utc(value: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("timestamp must be a non-empty string")
    text = value.strip().replace("Z", "+00:00")
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("timestamp must be timezone-aware")
    return dt.astimezone(timezone.utc)

def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

def _hash(value: Any) -> str:
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()

def assumptions_fingerprint(assumptions: ExecutionAssumptions) -> str:
    return "exec_" + _hash(asdict(assumptions))[:32]

def path_fingerprint(path: Sequence[MarketBar]) -> str:
    return "path_" + _hash([asdict(bar) for bar in path])[:32]

def validate_market_path(path: Sequence[MarketBar]) -> tuple[MarketBar, ...]:
    bars = tuple(path)
    if len(bars) < 2:
        raise ValueError("market path requires at least two bars")
    last = None
    for bar in bars:
        if not isinstance(bar, MarketBar):
            raise TypeError("market path must contain MarketBar objects")
        current = _parse_utc(bar.timestamp)
        if last is not None and current <= last:
            raise ValueError("market path must be strictly chronological")
        last = current
    return bars

def _execution_fill(
    *,
    side: str,
    market_price: float,
    requested_usd: float,
    liquidity_usd: float,
    assumptions: ExecutionAssumptions,
) -> ExecutionFill:
    if side not in {"buy", "sell"}:
        raise ValueError("side must be buy or sell")
    if market_price <= 0 or requested_usd <= 0:
        raise ValueError("market_price and requested_usd must be positive")
    if liquidity_usd < assumptions.minimum_liquidity_usd:
        return ExecutionFill(
            side=side, market_price=market_price, execution_price=market_price,
            requested_usd=requested_usd, filled_usd=0.0, fill_ratio=0.0,
            trading_fee_usd=0.0, network_fee_usd=0.0, slippage_pct=0.0,
            latency_ms=assumptions.latency_ms, latency_move_pct=0.0,
            partial_fill=False, rejected=True,
            rejection_reason="insufficient_liquidity",
        )
    capacity = liquidity_usd * assumptions.max_liquidity_utilization
    filled = min(requested_usd, capacity)
    if filled <= 0:
        raise ValueError("execution capacity must be positive")
    utilization = filled / liquidity_usd
    pressure = utilization / assumptions.max_liquidity_utilization
    slippage = min(
        assumptions.max_slippage_pct,
        assumptions.base_slippage_pct * (1.0 + 0.50 * pressure),
    )
    latency_move = min(
        assumptions.max_latency_move_pct,
        assumptions.latency_adverse_move_pct_per_second
        * (assumptions.latency_ms / 1000.0),
    )
    adverse = slippage + latency_move
    execution_price = (
        market_price * (1.0 + adverse)
        if side == "buy"
        else market_price * max(1e-12, 1.0 - adverse)
    )
    fee = filled * assumptions.trading_fee_rate
    return ExecutionFill(
        side=side,
        market_price=market_price,
        execution_price=execution_price,
        requested_usd=requested_usd,
        filled_usd=filled,
        fill_ratio=filled / requested_usd,
        trading_fee_usd=fee,
        network_fee_usd=assumptions.network_fee_usd,
        slippage_pct=slippage,
        latency_ms=assumptions.latency_ms,
        latency_move_pct=latency_move,
        partial_fill=filled + 1e-12 < requested_usd,
        rejected=False,
        rejection_reason=None,
    )

def _exit_signal(
    *,
    plan: ExitPlan,
    entry_market_price: float,
    current_price: float,
    high_price: float,
    bar_index: int,
    bar: MarketBar,
    entry_liquidity: float,
    partial_taken: bool,
) -> tuple[str | None, float]:
    ret = current_price / entry_market_price - 1.0
    high_ret = high_price / entry_market_price - 1.0
    stop_price = entry_market_price * (1.0 - plan.stop_loss_pct)
    tp_price = entry_market_price * (1.0 + plan.take_profit_pct)
    trailing_price = high_price * (1.0 - plan.trailing_distance_pct)

    if current_price <= stop_price:
        return "stop_loss", 1.0

    if plan.architecture == "fixed_tp_sl":
        if current_price >= tp_price:
            return "take_profit", 1.0

    elif plan.architecture == "trailing_profit":
        if high_ret >= plan.trailing_activation_pct and current_price <= trailing_price:
            return "trailing_profit", 1.0

    elif plan.architecture == "trailing_stop":
        if high_ret >= plan.trailing_stop_activation_pct and current_price <= trailing_price:
            return "trailing_stop", 1.0

    elif plan.architecture == "hybrid":
        if current_price >= tp_price:
            return "fixed_take_profit", 1.0
        if high_ret >= plan.trailing_activation_pct and current_price <= trailing_price:
            return "hybrid_trailing", 1.0

    elif plan.architecture == "break_even":
        if high_ret >= plan.break_even_activation_pct and current_price <= entry_market_price:
            return "break_even", 1.0
        if current_price >= tp_price:
            return "take_profit", 1.0

    elif plan.architecture == "partial_exit":
        if not partial_taken and ret >= plan.partial_take_profit_pct:
            return "partial_take_profit", plan.partial_fraction
        if current_price >= tp_price:
            return "take_profit", 1.0

    elif plan.architecture == "dynamic_exit":
        if high_ret >= plan.dynamic_tighten_after_pct:
            dynamic_floor = high_price * (1.0 - plan.dynamic_stop_pct)
            if current_price <= dynamic_floor:
                return "dynamic_trailing", 1.0
        if current_price >= tp_price:
            return "take_profit", 1.0

    elif plan.architecture == "momentum_exit":
        if bar.momentum is not None and bar.momentum <= plan.momentum_exit_threshold:
            return "momentum_exit", 1.0
        if current_price >= tp_price:
            return "take_profit", 1.0

    elif plan.architecture == "liquidity_exit":
        if bar.liquidity_usd <= entry_liquidity * plan.liquidity_exit_fraction:
            return "liquidity_exit", 1.0
        if current_price >= tp_price:
            return "take_profit", 1.0

    elif plan.architecture == "time_exit":
        if bar_index >= plan.time_limit_bars:
            return "time_exit", 1.0
        if current_price >= tp_price:
            return "take_profit", 1.0

    return None, 0.0

def replay_counterfactual(
    *,
    opportunity_id: str,
    correlation_group_id: str,
    evaluation_id: str,
    strategy_id: str,
    ruleset_fingerprint: str,
    decision: str,
    position_size_usd: float,
    path: Sequence[MarketBar],
    exit_plan: ExitPlan,
    assumptions: ExecutionAssumptions | None = None,
) -> CounterfactualOutcome:
    if decision not in {"ENTER", "WAIT", "REJECT"}:
        raise ValueError("decision must be ENTER, WAIT, or REJECT")
    if not all(isinstance(x, str) and x.strip() for x in (
        opportunity_id, correlation_group_id, evaluation_id,
        strategy_id, ruleset_fingerprint,
    )):
        raise ValueError("canonical identities must be non-empty")
    if position_size_usd <= 0:
        raise ValueError("position_size_usd must be positive")

    bars = validate_market_path(path)
    assumptions = assumptions or ExecutionAssumptions()
    pfp = path_fingerprint(bars)
    afp = assumptions_fingerprint(assumptions)
    outcome_seed = {
        "opportunity_id": opportunity_id,
        "evaluation_id": evaluation_id,
        "strategy_id": strategy_id,
        "ruleset_fingerprint": ruleset_fingerprint,
        "decision": decision,
        "position_size_usd": float(position_size_usd),
        "exit_plan": asdict(exit_plan),
        "path_fingerprint": pfp,
        "assumptions_fingerprint": afp,
    }
    outcome_id = "cfout_" + _hash(outcome_seed)[:32]

    if decision != "ENTER":
        return CounterfactualOutcome(
            schema_version=OUTCOME_SCHEMA_VERSION,
            outcome_id=outcome_id,
            opportunity_id=opportunity_id,
            correlation_group_id=correlation_group_id,
            evaluation_id=evaluation_id,
            strategy_id=strategy_id,
            ruleset_fingerprint=ruleset_fingerprint,
            exit_architecture=exit_plan.architecture,
            status="not_entered",
            exit_reason=decision.lower(),
            entry_timestamp=bars[0].timestamp,
            exit_timestamp=bars[0].timestamp,
            requested_position_usd=float(position_size_usd),
            entry_filled_usd=0.0,
            gross_proceeds_usd=0.0,
            total_fees_usd=0.0,
            realized_pnl_usd=0.0,
            realized_return_pct=0.0,
            mfe_pct=0.0,
            mae_pct=0.0,
            bars_held=0,
            partial_exit_count=0,
            entry_fill={},
            exit_fills=(),
            path_fingerprint=pfp,
            assumptions_fingerprint=afp,
            counterfactual=True,
            independent_market_observation=False,
            production_authority=False,
        )

    first = bars[0]
    entry = _execution_fill(
        side="buy",
        market_price=first.price,
        requested_usd=float(position_size_usd),
        liquidity_usd=first.liquidity_usd,
        assumptions=assumptions,
    )
    if entry.rejected or entry.filled_usd <= 0:
        return CounterfactualOutcome(
            schema_version=OUTCOME_SCHEMA_VERSION,
            outcome_id=outcome_id,
            opportunity_id=opportunity_id,
            correlation_group_id=correlation_group_id,
            evaluation_id=evaluation_id,
            strategy_id=strategy_id,
            ruleset_fingerprint=ruleset_fingerprint,
            exit_architecture=exit_plan.architecture,
            status="entry_rejected",
            exit_reason=entry.rejection_reason or "entry_rejected",
            entry_timestamp=first.timestamp,
            exit_timestamp=first.timestamp,
            requested_position_usd=float(position_size_usd),
            entry_filled_usd=0.0,
            gross_proceeds_usd=0.0,
            total_fees_usd=0.0,
            realized_pnl_usd=0.0,
            realized_return_pct=0.0,
            mfe_pct=0.0,
            mae_pct=0.0,
            bars_held=0,
            partial_exit_count=0,
            entry_fill=asdict(entry),
            exit_fills=(),
            path_fingerprint=pfp,
            assumptions_fingerprint=afp,
            counterfactual=True,
            independent_market_observation=False,
            production_authority=False,
        )

    token_qty = entry.filled_usd / entry.execution_price
    remaining_qty = token_qty
    entry_cost = entry.filled_usd + entry.trading_fee_usd + entry.network_fee_usd
    high = first.price
    min_ret = 0.0
    max_ret = 0.0
    gross_proceeds = 0.0
    exit_fills: list[Mapping[str, Any]] = []
    total_fees = entry.trading_fee_usd + entry.network_fee_usd
    partial_count = 0
    partial_taken = False
    exit_reason = "end_of_path"
    exit_timestamp = bars[-1].timestamp
    bars_held = len(bars) - 1

    for index, bar in enumerate(bars[1:], start=1):
        high = max(high, bar.price)
        ret = bar.price / first.price - 1.0
        max_ret = max(max_ret, ret)
        min_ret = min(min_ret, ret)
        reason, fraction = _exit_signal(
            plan=exit_plan,
            entry_market_price=first.price,
            current_price=bar.price,
            high_price=high,
            bar_index=index,
            bar=bar,
            entry_liquidity=first.liquidity_usd,
            partial_taken=partial_taken,
        )
        if reason is None:
            continue
        sell_qty = remaining_qty * fraction
        requested = sell_qty * bar.price
        fill = _execution_fill(
            side="sell",
            market_price=bar.price,
            requested_usd=requested,
            liquidity_usd=bar.liquidity_usd,
            assumptions=assumptions,
        )
        if fill.rejected or fill.filled_usd <= 0:
            continue
        # filled_usd is quote notional executed at execution_price. Convert it
        # back to token quantity at that same price; using market price leaves
        # a phantom residual whenever adverse sell slippage is applied.
        executable_qty = min(sell_qty, fill.filled_usd / fill.execution_price)
        proceeds = executable_qty * fill.execution_price
        remaining_qty -= executable_qty
        gross_proceeds += proceeds
        total_fees += fill.trading_fee_usd + fill.network_fee_usd
        exit_fills.append({**asdict(fill), "reason": reason, "token_quantity": executable_qty})
        if fraction < 1.0:
            partial_taken = True
            partial_count += 1
            continue
        exit_reason = reason
        exit_timestamp = bar.timestamp
        bars_held = index
        break

    if remaining_qty > 1e-15:
        final = bars[-1]
        requested = remaining_qty * final.price
        fill = _execution_fill(
            side="sell",
            market_price=final.price,
            requested_usd=requested,
            liquidity_usd=final.liquidity_usd,
            assumptions=assumptions,
        )
        if not fill.rejected and fill.filled_usd > 0:
            # Same quote-notional conversion for the forced end-of-path close.
            executable_qty = min(
                remaining_qty,
                fill.filled_usd / fill.execution_price,
            )
            proceeds = executable_qty * fill.execution_price
            remaining_qty -= executable_qty
            gross_proceeds += proceeds
            total_fees += fill.trading_fee_usd + fill.network_fee_usd
            exit_fills.append({
                **asdict(fill),
                "reason": "end_of_path" if exit_reason == "end_of_path" else "residual_close",
                "token_quantity": executable_qty,
            })
            exit_timestamp = final.timestamp

    status = "closed" if remaining_qty <= 1e-12 else "partially_open"
    realized = gross_proceeds - entry.filled_usd - total_fees
    realized_return = (realized / entry_cost * 100.0) if entry_cost > 0 else 0.0
    return CounterfactualOutcome(
        schema_version=OUTCOME_SCHEMA_VERSION,
        outcome_id=outcome_id,
        opportunity_id=opportunity_id,
        correlation_group_id=correlation_group_id,
        evaluation_id=evaluation_id,
        strategy_id=strategy_id,
        ruleset_fingerprint=ruleset_fingerprint,
        exit_architecture=exit_plan.architecture,
        status=status,
        exit_reason=exit_reason,
        entry_timestamp=first.timestamp,
        exit_timestamp=exit_timestamp,
        requested_position_usd=float(position_size_usd),
        entry_filled_usd=entry.filled_usd,
        gross_proceeds_usd=gross_proceeds,
        total_fees_usd=total_fees,
        realized_pnl_usd=realized,
        realized_return_pct=realized_return,
        mfe_pct=max_ret * 100.0,
        mae_pct=min_ret * 100.0,
        bars_held=bars_held,
        partial_exit_count=partial_count,
        entry_fill=asdict(entry),
        exit_fills=tuple(exit_fills),
        path_fingerprint=pfp,
        assumptions_fingerprint=afp,
        counterfactual=True,
        independent_market_observation=False,
        production_authority=False,
    )

def compare_exit_architectures(
    *,
    opportunity_id: str,
    correlation_group_id: str,
    evaluation_id: str,
    strategy_id: str,
    ruleset_fingerprint: str,
    position_size_usd: float,
    path: Sequence[MarketBar],
    plans: Iterable[ExitPlan],
    assumptions: ExecutionAssumptions | None = None,
) -> dict[str, Any]:
    plans = tuple(plans)
    if not plans:
        raise ValueError("at least one exit plan is required")
    outcomes = tuple(
        replay_counterfactual(
            opportunity_id=opportunity_id,
            correlation_group_id=correlation_group_id,
            evaluation_id=f"{evaluation_id}:{plan.architecture}",
            strategy_id=strategy_id,
            ruleset_fingerprint=ruleset_fingerprint,
            decision="ENTER",
            position_size_usd=position_size_usd,
            path=path,
            exit_plan=plan,
            assumptions=assumptions,
        )
        for plan in plans
    )
    return {
        "version": COUNTERFACTUAL_EXECUTION_VERSION,
        "opportunity_id": opportunity_id,
        "correlation_group_id": correlation_group_id,
        "independent_opportunity_count": 1,
        "counterfactual_outcome_count": len(outcomes),
        "outcomes": outcomes,
        "production_authority": False,
    }

def aggregate_correlated_outcomes(outcomes: Iterable[CounterfactualOutcome]) -> dict[str, Any]:
    rows = tuple(outcomes)
    opportunity_ids = {row.opportunity_id for row in rows}
    return {
        "counterfactual_outcomes": len(rows),
        "independent_opportunities": len(opportunity_ids),
        "correlated_outcomes": len(rows),
        "profitable_outcomes": sum(row.realized_pnl_usd > 0 for row in rows),
        "production_authority": False,
    }

def execution_contract() -> dict[str, Any]:
    return {
        "version": COUNTERFACTUAL_EXECUTION_VERSION,
        "outcome_schema_version": OUTCOME_SCHEMA_VERSION,
        "supported_exit_architectures": SUPPORTED_EXIT_ARCHITECTURES,
        "counterfactual_outcomes_are_independent_samples": False,
        "same_opportunity_across_exit_variants": True,
        "fees_required": True,
        "slippage_required": True,
        "liquidity_capacity_required": True,
        "partial_fills_modeled": True,
        "latency_required": True,
        "automatic_production_promotion": False,
        "champion_mutation": False,
        "paper_history_mutation": False,
        "wallet_authority": False,
        "real_money_execution": False,
    }
