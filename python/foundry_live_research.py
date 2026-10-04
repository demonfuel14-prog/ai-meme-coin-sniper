from __future__ import annotations

from dataclasses import asdict, is_dataclass, replace
from collections import deque
from datetime import datetime, timedelta, timezone
import hashlib
import inspect
import json
import math
import os
from pathlib import Path
import tempfile
from typing import Any, Iterable, Mapping

from python.foundry_candidate_evaluation import (
    build_feature_snapshot,
    evaluate_swarm_on_opportunity,
)
from python.strategy import calculate_score
from python.token_risk_engine import TokenRiskEngine

from python.foundry_counterfactual_execution import (
    ExecutionAssumptions,
    ExitPlan,
    MarketBar,
    replay_counterfactual,
)
from python.foundry_diversity import genome_distance
from python.foundry_historical_ingestion import (
    deduplicate_sources,
    discover_sources,
    iter_deduplicated_evidence,
)
from python.foundry_opportunity_reconstruction import (
    reconstruct_opportunities,
)
from python.foundry_performance_ranking import (
    calculate_strategy_performance,
)
from python.foundry_qualification import qualify_strategy
from python.foundry_research_pipeline import (
    commit_pipeline_batch,
    prepare_batch_from_reconstruction,
)
from python.foundry_research_swarm import (
    build_research_candidate,
    build_research_swarm,
    validate_research_swarm,
)
from python.foundry_sealed_forward_validation import (
    assert_candidate_not_trained_on_seal,
    seal_forward_evidence,
    verify_seal,
)
from python.foundry_strategy_store import (
    ALLOWED,
    LIFECYCLE,
    load_store,
)
from python.foundry_torture_chamber import (
    DEFAULT_SCENARIOS,
    run_torture_chamber,
)
from python.foundry_unified_intelligence import (
    build_contexts_from_reconstruction,
)
from python.foundry_walk_forward_validation import (
    build_walk_forward_folds,
    validate_no_walk_forward_leakage,
)


VERSION = "phase24_foundry_live_research_v1"
STATE_VERSION = "phase24_foundry_live_research_state_v1"

DEFAULT_MAX_OPPORTUNITIES_PER_CYCLE = 10
DEFAULT_PATH_HORIZON_SECONDS = 3600
DEFAULT_RESEARCH_POSITION_USD = 100.0
DEFAULT_MAX_CORRELATED_EVIDENCE_PER_KIND = 250
DEFAULT_MAX_RUNTIME_OPPORTUNITIES = 2500

AUTOMATIC_PRODUCTION_PROMOTION = False
PRODUCTION_RUNTIME_CONNECTED = False
WALLET_AUTHORITY = False
REAL_MONEY_EXECUTION_AUTHORITY = False

ACTIVE_LIFECYCLE_STATUSES = frozenset({
    "PROMISING",
    "VALIDATION",
    "SEALED_TESTING",
    "QUALIFIED",
})


SNAPSHOT_FIELDS = (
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
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_time(value: Any) -> datetime | None:
    if value is None:
        return None

    try:
        text = str(value).strip()

        if text.endswith("Z"):
            text = text[:-1] + "+00:00"

        parsed = datetime.fromisoformat(text)

        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)

        return parsed.astimezone(timezone.utc)

    except Exception:
        return None


def _number(value: Any) -> float | None:
    try:
        if value is None or isinstance(value, bool):
            return None

        result = float(value)

        if not math.isfinite(result):
            return None

        return result

    except (TypeError, ValueError):
        return None


def _pick(mapping: Mapping[str, Any], *names: str) -> Any:
    for name in names:
        if name in mapping and mapping[name] is not None:
            return mapping[name]

    return None


def _stable_hash(value: Any) -> str:
    payload = json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )

    return hashlib.sha256(
        payload.encode("utf-8")
    ).hexdigest()


def _decision_fingerprint(opportunity: Any) -> str:
    """Fingerprint only information available at the strategy decision time.

    Correlated/outcome evidence can arrive after an opportunity is created.
    Including that later evidence in the candidate-consumption fingerprint
    caused the same market opportunity to be re-evaluated every cycle.
    """
    # opportunity_id is the canonical independent-sample identity.  The
    # bounded live evidence window can legitimately rotate which raw record is
    # the anchor for an existing time bucket; anchor/features must therefore
    # not make an already-consumed opportunity look new again.  Candidate
    # genome changes already produce new candidate IDs/state.
    return _stable_hash({
        "opportunity_id": str(opportunity.opportunity_id),
        "correlation_group_id": str(opportunity.correlation_group_id),
        "token_address": str(opportunity.token_address),
        "observed_at": str(opportunity.observed_at),
    })


def _safe_value(value: Any) -> Any:
    if isinstance(value, float):
        if math.isnan(value):
            return None

        if math.isinf(value):
            return 999999.0 if value > 0 else -999999.0

        return value

    if isinstance(value, Mapping):
        return {
            str(key): _safe_value(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [
            _safe_value(item)
            for item in value
        ]

    return value


def _dump_safe_json(value: Any, handle: Any, level: int = 0) -> None:
    """Stream JSON without cloning the full Foundry state in memory.

    This preserves _safe_value's non-finite-float semantics while avoiding
    the second full object graph that _safe_value(payload) previously built
    immediately before persistence.
    """
    indent = "  " * level
    child_indent = "  " * (level + 1)

    if isinstance(value, float):
        if math.isnan(value):
            handle.write("null")
        elif math.isinf(value):
            handle.write("999999.0" if value > 0 else "-999999.0")
        else:
            handle.write(json.dumps(value))
        return

    if value is None or isinstance(value, (bool, int, str)):
        handle.write(json.dumps(value, ensure_ascii=False))
        return

    if isinstance(value, Mapping):
        items = sorted(
            ((str(key), item) for key, item in value.items()),
            key=lambda item: item[0],
        )
        handle.write("{")
        if items:
            handle.write("\n")
            for index, (key, item) in enumerate(items):
                handle.write(child_indent)
                handle.write(json.dumps(key, ensure_ascii=False))
                handle.write(": ")
                _dump_safe_json(item, handle, level + 1)
                if index + 1 < len(items):
                    handle.write(",")
                handle.write("\n")
            handle.write(indent)
        handle.write("}")
        return

    if isinstance(value, (list, tuple)):
        handle.write("[")
        if value:
            handle.write("\n")
            for index, item in enumerate(value):
                handle.write(child_indent)
                _dump_safe_json(item, handle, level + 1)
                if index + 1 < len(value):
                    handle.write(",")
                handle.write("\n")
            handle.write(indent)
        handle.write("]")
        return

    handle.write(json.dumps(str(value), ensure_ascii=False))


def _atomic_write(path: Path, payload: Mapping[str, Any]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    # Do not use .tmp/.partial/.pending because production startup
    # hardening treats old files with those suffixes as stale artifacts.
    fd, scratch = tempfile.mkstemp(
        prefix="." + path.name + ".write-",
        dir=str(path.parent),
    )

    try:
        with os.fdopen(
            fd,
            "w",
            encoding="utf-8",
            newline="\n",
        ) as handle:
            _dump_safe_json(payload, handle)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())

        os.replace(scratch, path)

    finally:
        if os.path.exists(scratch):
            os.unlink(scratch)


def _load_json(path: Path, default: Mapping[str, Any]) -> dict[str, Any]:
    path = Path(path)

    if not path.exists():
        return dict(default)

    try:
        payload = json.loads(
            path.read_text(encoding="utf-8")
        )

    except Exception as exc:
        raise ValueError(
            "invalid Foundry live research state: "
            + str(exc)
        ) from exc

    if not isinstance(payload, dict):
        raise ValueError(
            "invalid Foundry live research state root"
        )

    return payload


def _empty_state() -> dict[str, Any]:
    return {
        "version": STATE_VERSION,
        "updated_at": None,
        "cycle_count": 0,
        "candidates": {},
        "opportunities": {},
        "last_telemetry": {},
    }


def _construct(cls: type, values: Mapping[str, Any]) -> Any | None:
    signature = inspect.signature(cls)
    kwargs: dict[str, Any] = {}

    for name, parameter in signature.parameters.items():
        if name == "self":
            continue

        value = values.get(name)

        if value is not None:
            kwargs[name] = value
            continue

        if parameter.default is inspect.Parameter.empty:
            return None

    try:
        return cls(**kwargs)

    except Exception:
        return None


def _snapshot_from_context(context: Any):
    features = dict(
        getattr(context, "decision_features", {})
        or {}
    )

    aliases = {
        "base_score": (
            "base_score",
            "score",
        ),
        "confirmation_count": (
            "confirmation_count",
            "confirmations",
        ),
        "breakout": (
            "breakout",
            "breakout_confirmed",
        ),
        "pullback": (
            "pullback",
            "pullback_confirmed",
        ),
        "buy_pressure": (
            "buy_pressure",
            "buy_pressure_24h",
        ),
        "confirmation_quality": (
            "confirmation_quality",
            "confirmation_score",
            "entry_confirmation_score",
        ),
        "momentum_acceleration": (
            "momentum_acceleration",
        ),
        "buy_pressure_5m": (
            "buy_pressure_5m",
            "m5_buy_pressure",
        ),
        "price_change_5m_pct": (
            "price_change_5m_pct",
            "price_change_m5_pct",
        ),
        "price_change_1m_pct": (
            "price_change_1m_pct",
            "price_change_m1_pct",
        ),
        "liquidity_usd": (
            "liquidity_usd",
            "liquidity",
        ),
        "liquidity_stable": (
            "liquidity_stable",
        ),
        "liquidity_deteriorating": (
            "liquidity_deteriorating",
        ),
        "liquidity_quality_score": (
            "liquidity_quality_score",
            "liquidity_score",
            "quality_score",
        ),
        "risk_grade": (
            "risk_grade",
            "risk_classification",
        ),
        "risk_score": (
            "risk_score",
            "token_risk_score",
        ),
        "regime": (
            "regime",
            "market_regime",
        ),
        "setup_quality": (
            "setup_quality",
        ),
        "same_regime_open_positions": (
            "same_regime_open_positions",
            "open_positions_same_regime",
        ),
        "expected_slippage_pct": (
            "expected_slippage_pct",
        ),
        "expected_round_trip_cost_pct": (
            "expected_round_trip_cost_pct",
            "round_trip_cost_pct",
        ),
        "expected_latency_ms": (
            "expected_latency_ms",
        ),
        "expected_after_cost_edge_pct": (
            "expected_after_cost_edge_pct",
        ),
        "volume_velocity_ratio_m5_vs_h1": (
            "volume_velocity_ratio_m5_vs_h1",
        ),
        "token_age_minutes": (
            "token_age_minutes",
        ),
        "transactions_24h": (
            "transactions_24h",
        ),
    }

    values: dict[str, Any] = {}

    for target, names in aliases.items():
        values[target] = _pick(
            features,
            *names,
        )

    # Execution latency/slippage are properties of the same simulation model
    # used by counterfactual replay. Raw market observations do not carry
    # these fields, so leaving them None made every candidate with execution
    # gates WAIT forever. Use the declared research execution assumptions
    # rather than inventing market data.
    # Reconstruct canonical decision-time scanner score from the raw
    # market fields used by the production scanner. A generic historical
    # "score" field can be absent or belong to a different research layer.
    liquidity_for_score = _number(_pick(features, "liquidity_usd", "liquidity"))
    volume_for_score = _number(_pick(features, "volume_24h_usd", "volume_24h", "volume_usd"))
    buys_for_score = _number(_pick(features, "buys_24h", "buys", "buy_count_24h"))
    sells_for_score = _number(_pick(features, "sells_24h", "sells", "sell_count_24h"))
    if all(value is not None for value in (liquidity_for_score, volume_for_score, buys_for_score, sells_for_score)):
        values["base_score"] = calculate_score(
            liquidity_for_score,
            volume_for_score,
            buys_for_score,
            sells_for_score,
        )

    # Token-risk intelligence is computed only from fields available at the
    # decision timestamp. The engine explicitly marks unavailable on-chain
    # checks rather than fabricating them.
    if values.get("risk_grade") is None or values.get("risk_score") is None:
        price_for_risk = _number(_pick(features, "price", "price_usd", "current_price", "market_price"))
        if all(value is not None for value in (price_for_risk, liquidity_for_score, volume_for_score, buys_for_score, sells_for_score)):
            try:
                risk = TokenRiskEngine().assess({
                    "timestamp": context.decision_at,
                    "address": str(getattr(context, "token_address", None) or context.opportunity_id),
                    "name": str(_pick(features, "name", "token_name") or "UNKNOWN"),
                    "symbol": str(_pick(features, "symbol", "token_symbol") or "UNKNOWN"),
                    "price": price_for_risk,
                    "liquidity_usd": liquidity_for_score,
                    "volume_24h_usd": volume_for_score,
                    "buys_24h": int(buys_for_score),
                    "sells_24h": int(sells_for_score),
                })
                values["risk_grade"] = risk.classification
                values["risk_score"] = risk.risk_score
            except Exception:
                pass

    # UNKNOWN is an explicit allowed regime in the Foundry genome. Treat
    # unavailable regime evidence as UNKNOWN instead of a missing feature;
    # this preserves the genome's intended fallback without inventing a
    # directional market regime.
    if values.get("regime") is None:
        values["regime"] = "UNKNOWN"

    # Derive transaction-based features only from decision-time fields.
    # This is deterministic and uses no future/outcome information.
    buys = _number(_pick(features, "buys_24h", "buys", "buy_count_24h"))
    sells = _number(_pick(features, "sells_24h", "sells", "sell_count_24h"))
    if buys is not None and sells is not None:
        total_transactions = max(0.0, buys) + max(0.0, sells)
        if values.get("transactions_24h") is None:
            values["transactions_24h"] = int(total_transactions)
        if values.get("buy_pressure") is None and total_transactions > 0:
            values["buy_pressure"] = max(0.0, buys) / total_transactions

    assumptions = ExecutionAssumptions()
    if values.get("expected_slippage_pct") is None:
        values["expected_slippage_pct"] = assumptions.base_slippage_pct
    if values.get("expected_latency_ms") is None:
        values["expected_latency_ms"] = assumptions.latency_ms
    if values.get("expected_round_trip_cost_pct") is None:
        network_cost_pct = (
            (2.0 * assumptions.network_fee_usd)
            / DEFAULT_RESEARCH_POSITION_USD
        )
        values["expected_round_trip_cost_pct"] = (
            (2.0 * assumptions.trading_fee_rate)
            + (2.0 * assumptions.base_slippage_pct)
            + network_cost_pct
        )

    return build_feature_snapshot(
        opportunity_id=context.opportunity_id,
        correlation_group_id=context.correlation_group_id,
        context_id=context.context_id,
        decision_at=context.decision_at,
        **values,
    )


def _market_bar(record: Any) -> MarketBar | None:
    payload = dict(
        getattr(record, "raw_payload", {})
        or {}
    )

    timestamp = (
        getattr(record, "event_time", None)
        or getattr(record, "available_at", None)
        or _pick(
            payload,
            "timestamp",
            "observed_at",
            "created_at",
        )
    )

    price = _number(
        _pick(
            payload,
            "price",
            "price_usd",
            "current_price",
            "market_price",
            "market_price_at_signal",
        )
    )

    liquidity = _number(
        _pick(
            payload,
            "liquidity_usd",
            "liquidity",
            "liquidity_at_entry",
        )
    )

    if not timestamp or price is None or price <= 0:
        return None

    values = {
        "timestamp": str(timestamp),
        "price": price,
        "liquidity_usd": liquidity,
        "volume_usd": _number(
            _pick(
                payload,
                "volume_usd",
                "volume_24h_usd",
                "volume_24h",
                "volume",
            )
        ),
        "volume_24h_usd": _number(
            _pick(
                payload,
                "volume_24h_usd",
                "volume_24h",
                "volume",
            )
        ),
        "buys": _number(
            _pick(
                payload,
                "buys",
                "buys_24h",
            )
        ),
        "sells": _number(
            _pick(
                payload,
                "sells",
                "sells_24h",
            )
        ),
        "buy_pressure": _number(
            _pick(
                payload,
                "buy_pressure",
                "buy_pressure_24h",
            )
        ),
        "momentum": _number(
            _pick(
                payload,
                "momentum",
                "momentum_score",
            )
        ),
    }

    return _construct(
        MarketBar,
        values,
    )


def _market_paths(
    evidence: Iterable[Any],
    opportunities: Iterable[Any],
    *,
    horizon_seconds: int,
) -> dict[str, tuple[MarketBar, ...]]:
    by_token: dict[str, list[tuple[datetime, MarketBar]]] = {}

    for record in evidence:
        if getattr(record, "source_kind", "") != "market_observation":
            continue

        token = getattr(record, "token_address", None)

        if not token:
            continue

        when = _parse_time(
            getattr(record, "event_time", None)
            or getattr(record, "available_at", None)
        )

        bar = _market_bar(record)

        if when is None or bar is None:
            continue

        by_token.setdefault(
            str(token),
            [],
        ).append(
            (when, bar)
        )

    for rows in by_token.values():
        rows.sort(
            key=lambda item: (
                item[0],
                str(getattr(item[1], "timestamp", "")),
            )
        )

    result: dict[str, tuple[MarketBar, ...]] = {}

    for opportunity in opportunities:
        start = _parse_time(
            opportunity.observed_at
        )

        if start is None:
            continue

        end = start + timedelta(
            seconds=horizon_seconds
        )

        rows = [
            bar
            for when, bar
            in by_token.get(
                str(opportunity.token_address),
                [],
            )
            if start <= when <= end
        ]

        unique: list[MarketBar] = []
        identities: set[tuple[str, float]] = set()

        for bar in rows:
            identity = (
                str(getattr(bar, "timestamp", "")),
                float(getattr(bar, "price", 0.0)),
            )

            if identity in identities:
                continue

            identities.add(identity)
            unique.append(bar)

        if len(unique) >= 2:
            result[
                opportunity.opportunity_id
            ] = tuple(unique)

    return result


def _exit_plan(candidate: Any) -> ExitPlan | None:
    exit_genome = getattr(getattr(candidate, "genome", None), "exit", None)
    if exit_genome is None:
        return None
    source = asdict(exit_genome) if is_dataclass(exit_genome) else dict(exit_genome) if isinstance(exit_genome, Mapping) else {}
    architecture = str(source.get("architecture") or "FIXED").upper()
    architecture_map = {
        "FIXED": "fixed_tp_sl", "TRAILING_PROFIT": "trailing_profit",
        "TRAILING_STOP": "trailing_stop", "HYBRID": "hybrid",
        "BREAK_EVEN": "break_even", "PARTIAL": "partial_exit",
        "DYNAMIC": "dynamic_exit", "MOMENTUM": "momentum_exit",
        "LIQUIDITY": "liquidity_exit", "TIME": "time_exit",
    }
    hold_minutes = max(1, int(source.get("max_hold_minutes") or 120))
    values = {
        "architecture": architecture_map.get(architecture, architecture.lower()),
        "stop_loss_pct": float(source.get("fixed_stop_loss_pct", 0.20)),
        "take_profit_pct": float(source.get("fixed_take_profit_pct", 0.05)),
        "trailing_activation_pct": float(source.get("trailing_profit_activation_pct", 0.05)),
        "trailing_stop_activation_pct": float(source.get("trailing_stop_activation_pct", 0.0)),
        "trailing_distance_pct": float(
            source.get("trailing_profit_distance_pct", 0.02)
            if architecture in {"TRAILING_PROFIT", "HYBRID"}
            else source.get("trailing_stop_distance_pct", 0.02)
        ),
        "break_even_activation_pct": float(source.get("break_even_activation_pct", 0.03)),
        "partial_take_profit_pct": float(source.get("partial_take_profit_pct", 0.05)),
        "partial_fraction": float(source.get("partial_exit_fraction", 0.50)),
        "time_limit_bars": hold_minutes,
        "momentum_exit_threshold": float(source.get("momentum_exit_threshold", -0.10)),
        "liquidity_exit_fraction": float(source.get("liquidity_exit_fraction", 0.60)),
        "dynamic_tighten_after_pct": float(source.get("dynamic_tighten_after_pct", 0.10)),
        "dynamic_stop_pct": float(source.get("dynamic_stop_pct", 0.03)),
    }
    return _construct(ExitPlan, values)


def _position_size(candidate: Any, snapshot: Any | None = None) -> float:
    sizing = getattr(getattr(candidate, "genome", None), "sizing", None)
    source = asdict(sizing) if sizing is not None and is_dataclass(sizing) else {}
    base = _number(source.get("base_position_usd")) or DEFAULT_RESEARCH_POSITION_USD
    minimum = _number(source.get("min_position_usd")) or 1.0
    maximum = _number(source.get("max_position_usd")) or max(base, minimum)
    size = base
    if snapshot is not None and bool(source.get("setup_quality_adjustment", False)):
        quality = _number(getattr(snapshot, "setup_quality", None))
        if quality is not None:
            quality = max(0.0, min(1.0, quality))
            size *= 0.5 + quality
    if snapshot is not None and bool(source.get("risk_adjustment", False)):
        grade = str(getattr(snapshot, "risk_grade", "") or "").upper()
        if grade == "WARN":
            size *= 0.65
    if snapshot is not None and bool(source.get("liquidity_adjustment", False)):
        liquidity = _number(getattr(snapshot, "liquidity_usd", None))
        cap = _number(source.get("max_liquidity_utilization_pct"))
        if liquidity is not None and cap is not None and cap > 0:
            # Reserve execution-capacity headroom for the eventual exit.
            # Entering at the simulator's full 2% liquidity capacity can make
            # an otherwise valid winning path impossible to fully liquidate
            # after even a modest price increase, leaving every trade
            # partially_open. Use at most half of the simulator capacity.
            simulator_entry_cap = (
                ExecutionAssumptions().max_liquidity_utilization * 0.5
            )
            size = min(
                size,
                liquidity * min(cap, simulator_entry_cap),
            )
    return max(minimum, min(size, maximum))


def _compact_outcome(
    outcome: Any,
    *,
    timestamp: str,
    scope: str,
) -> dict[str, Any]:
    payload = (
        asdict(outcome)
        if is_dataclass(outcome)
        else dict(outcome)
    )

    return _safe_value(
        {
            **payload,
            "timestamp": timestamp,
            "decision_time": timestamp,
            "scope": scope,
            "path_quality":
                "repeated_market_observations",
        }
    )


def _performance(
    outcomes: Iterable[Mapping[str, Any]],
    candidate_id: str,
) -> dict[str, Any] | None:
    rows = list(outcomes)

    if not rows:
        return None

    try:
        performance = (
            calculate_strategy_performance(
                rows,
                strategy_id=candidate_id,
            )
        )

    except Exception:
        return None

    return _safe_value(
        asdict(performance)
    )


def _walk_forward_pass_rate(
    rows: list[Mapping[str, Any]],
    candidate_id: str,
) -> float:
    # Walk-forward windows are defined over independent opportunities, not
    # raw correlated/repeated outcome rows. Keep one deterministic outcome
    # per canonical opportunity before constructing temporal folds.
    ordered = sorted(
        rows,
        key=lambda row: (
            str(row.get("timestamp") or row.get("decision_time") or ""),
            str(row.get("opportunity_id") or ""),
            str(row.get("outcome_id") or ""),
        ),
    )
    unique_rows = []
    seen_ids = set()
    for row in ordered:
        opportunity_id = str(row.get("opportunity_id") or "")
        if not opportunity_id or opportunity_id in seen_ids:
            continue
        seen_ids.add(opportunity_id)
        unique_rows.append(row)

    if len(unique_rows) < 30:
        return 0.0

    try:
        folds = build_walk_forward_folds(
            unique_rows,
            min_train=20,
            validation_size=10,
        )

        if not folds:
            return 0.0

        if not validate_no_walk_forward_leakage(
            folds
        ):
            return 0.0

    except Exception:
        return 0.0

    passed = 0

    for fold in folds:
        try:
            perf = calculate_strategy_performance(
                fold.validate,
                strategy_id=candidate_id,
            )

        except Exception:
            continue

        pf = perf.profit_factor
        fold_passed = (
            perf.expectancy_usd > 0
            and pf is not None
            and pf >= 1.0
            and perf.max_drawdown_pct <= 30.0
        )
        if fold_passed:
            passed += 1

    return passed / len(folds)


def _sealed_forward_pass(
    training_rows: list[Mapping[str, Any]],
    forward_rows: list[Mapping[str, Any]],
    candidate_id: str,
) -> tuple[bool, int]:
    forward_ids = {
        str(row.get("opportunity_id") or "")
        for row in forward_rows
        if row.get("opportunity_id")
    }

    if len(forward_ids) < 10:
        return False, len(forward_ids)

    try:
        sealed = seal_forward_evidence(
            forward_rows
        )

        if not verify_seal(sealed):
            return False, len(forward_ids)

        training_ids = {
            str(row.get("opportunity_id") or "")
            for row in training_rows
            if row.get("opportunity_id")
        }

        assert_candidate_not_trained_on_seal(
            training_ids,
            sealed,
        )

        perf = calculate_strategy_performance(
            forward_rows,
            strategy_id=candidate_id,
        )

    except Exception:
        return False, len(forward_ids)

    pf = perf.profit_factor

    passed = (
        perf.executed_trades >= 5
        and perf.expectancy_usd > 0
        and pf is not None
        and pf >= 1.1
        and perf.max_drawdown_pct <= 30.0
    )

    return passed, len(forward_ids)


def _stress_pass_rate(
    rows: list[Mapping[str, Any]],
    candidate_id: str,
) -> float:
    if len(
        {
            str(row.get("opportunity_id") or "")
            for row in rows
            if row.get("opportunity_id")
        }
    ) < 30:
        return 0.0

    def evaluate(scenario: Mapping[str, Any]) -> Mapping[str, Any]:
        stressed: list[dict[str, Any]] = []

        fee_multiplier = 1.0
        slippage_multiplier = 1.0
        latency_multiplier = 1.0
        liquidity_multiplier = 1.0

        for key, raw_value in scenario.items():
            value = _number(raw_value)

            if value is None:
                continue

            lowered = str(key).lower()

            if "fee" in lowered and "mult" in lowered:
                fee_multiplier = max(
                    fee_multiplier,
                    value,
                )

            if "slippage" in lowered and "mult" in lowered:
                slippage_multiplier = max(
                    slippage_multiplier,
                    value,
                )

            if "latency" in lowered and "mult" in lowered:
                latency_multiplier = max(
                    latency_multiplier,
                    value,
                )

            if "liquidity" in lowered and "mult" in lowered:
                liquidity_multiplier = value

        for row in rows:
            clone = dict(row)

            if clone.get("status") != "closed":
                stressed.append(clone)
                continue

            pnl = _number(
                clone.get("realized_pnl_usd")
            ) or 0.0

            fees = _number(
                clone.get("total_fees_usd")
            ) or 0.0

            requested = _number(
                clone.get("requested_position_usd")
            ) or DEFAULT_RESEARCH_POSITION_USD

            penalty = (
                fees
                * max(
                    0.0,
                    fee_multiplier - 1.0,
                )
            )

            penalty += (
                requested
                * 0.001
                * max(
                    0.0,
                    slippage_multiplier - 1.0,
                )
            )

            penalty += (
                requested
                * 0.0005
                * max(
                    0.0,
                    latency_multiplier - 1.0,
                )
            )

            if (
                liquidity_multiplier > 0
                and liquidity_multiplier < 1.0
            ):
                penalty += (
                    requested
                    * 0.001
                    * (
                        (1.0 / liquidity_multiplier)
                        - 1.0
                    )
                )

            clone["realized_pnl_usd"] = (
                pnl - penalty
            )

            stressed.append(clone)

        try:
            perf = calculate_strategy_performance(
                stressed,
                strategy_id=candidate_id,
            )

            return {
                "expectancy_usd":
                    perf.expectancy_usd,
                "max_drawdown_pct":
                    perf.max_drawdown_pct,
            }

        except Exception:
            return {
                "expectancy_usd": 0.0,
                "max_drawdown_pct": 100.0,
            }

    try:
        results = run_torture_chamber(
            evaluate,
            DEFAULT_SCENARIOS,
            min_expectancy_usd=0.0,
            max_drawdown_pct=35.0,
        )

    except Exception:
        return 0.0

    if not results:
        return 0.0

    return (
        sum(
            bool(result.passed)
            for result in results
        )
        / len(results)
    )


def _candidate_state(
    state: dict[str, Any],
    candidate: Any,
) -> dict[str, Any]:
    candidates = state.setdefault(
        "candidates",
        {},
    )

    existing = candidates.get(
        candidate.candidate_id
    )

    if isinstance(existing, dict):
        return existing

    created = {
        "candidate_id":
            candidate.candidate_id,
        "island_id":
            candidate.island_id,
        "generation":
            candidate.generation,
        "created_at":
            _utc_now(),
        "opportunity_fingerprints":
            {},
        "training_opportunity_ids":
            [],
        "forward_opportunity_ids":
            [],
        "action_counts": {
            "ENTER": 0,
            "WAIT": 0,
            "REJECT": 0,
        },
        "outcomes": {},
        "performance": None,
        "walk_forward_pass_rate": 0.0,
        "sealed_forward_pass": False,
        "sealed_forward_opportunities": 0,
        "stress_pass_rate": 0.0,
        "parameter_robustness": 0.0,
        "qualification": {},
    }

    candidates[
        candidate.candidate_id
    ] = created

    return created


def _transition(
    record: dict[str, Any],
    new_status: str,
) -> None:
    current = str(
        record.get("status")
        or "PROMISING"
    )

    if current == new_status:
        return

    if new_status not in LIFECYCLE:
        raise ValueError(
            "invalid Foundry lifecycle status"
        )

    if new_status not in ALLOWED.get(
        current,
        set(),
    ):
        raise ValueError(
            "invalid Foundry lifecycle transition "
            + current
            + " -> "
            + new_status
        )

    record["status"] = new_status
    record["updated_at"] = _utc_now()


def _parameter_robustness(
    candidate: Any,
    plan: Any,
    performance_by_id: Mapping[str, Mapping[str, Any] | None],
) -> float:
    neighbors = []

    for other in plan.candidates:
        if other.candidate_id == candidate.candidate_id:
            continue

        if other.island_id != candidate.island_id:
            continue

        perf = performance_by_id.get(
            other.candidate_id
        )

        if not perf:
            continue

        try:
            distance = genome_distance(
                candidate.genome,
                other.genome,
            )

        except Exception:
            continue

        neighbors.append(
            (
                float(distance),
                other.candidate_id,
                perf,
            )
        )

    neighbors.sort(
        key=lambda item: (
            item[0],
            item[1],
        )
    )

    local = neighbors[:5]

    if len(local) < 3:
        return 0.0

    passing = 0

    for _, _, perf in local:
        pf = _number(
            perf.get("profit_factor")
        )

        if (
            (_number(
                perf.get("expectancy_usd")
            ) or 0.0) > 0
            and pf is not None
            and pf >= 1.0
            and (
                _number(perf.get("max_drawdown_pct"))
                if _number(perf.get("max_drawdown_pct")) is not None
                else 100.0
            ) <= 35.0
        ):
            passing += 1

    return passing / len(local)


def safety_manifest() -> dict[str, Any]:
    return {
        "version": VERSION,
        "research_only": True,
        "independent_opportunity_accounting": True,
        "full_evidence_reconstruction": True,
        "leakage_safe_intelligence": True,
        "counterfactual_execution": True,
        "realistic_execution_required": True,
        "walk_forward_validation": True,
        "sealed_forward_validation": True,
        "sealed_forward_requires_post_candidate_evidence": True,
        "torture_chamber": True,
        "parameter_neighborhood_robustness": True,
        "qualification_gate": True,
        "automatic_production_promotion":
            AUTOMATIC_PRODUCTION_PROMOTION,
        "production_runtime_connected":
            PRODUCTION_RUNTIME_CONNECTED,
        "wallet_authority":
            WALLET_AUTHORITY,
        "real_money_execution_authority":
            REAL_MONEY_EXECUTION_AUTHORITY,
    }



# PHASE24_STABLE_EVIDENCE_RETRY_BEGIN
def _load_stable_evidence(
    evidence_root,
    *,
    max_attempts: int = 5,
):
    """
    Materialize one internally consistent read-only evidence view.

    Production evidence writers may atomically replace a source after
    discovery but before normalization. The historical-ingestion hash
    guard correctly detects that race. Retry the entire read so a
    transient writer cannot degrade the autonomous Foundry worker.

    This function never writes to the evidence root.
    """

    if max_attempts < 1:
        raise ValueError(
            "max_attempts must be at least 1"
        )

    last_error = None

    for _attempt in range(max_attempts):
        try:
            sources = discover_sources(
                evidence_root
            )

            deduplicated_sources = (
                deduplicate_sources(
                    sources
                )
            )

            max_market = int(os.environ.get("FOUNDRY_MAX_MARKET_EVIDENCE_RECORDS", "2000"))
            if max_market < 100:
                raise ValueError("FOUNDRY_MAX_MARKET_EVIDENCE_RECORDS must be >= 100")
            market = deque(maxlen=max_market)
            max_correlated = int(os.environ.get(
                "FOUNDRY_MAX_CORRELATED_EVIDENCE_PER_KIND",
                str(DEFAULT_MAX_CORRELATED_EVIDENCE_PER_KIND),
            ))
            if max_correlated < 50:
                raise ValueError("FOUNDRY_MAX_CORRELATED_EVIDENCE_PER_KIND must be >= 50")
            correlated_by_kind: dict[str, deque] = {}
            for record in iter_deduplicated_evidence(deduplicated_sources):
                if record.source_kind == "market_observation":
                    market.append(record)
                else:
                    correlated_by_kind.setdefault(
                        str(record.source_kind),
                        deque(maxlen=max_correlated),
                    ).append(record)
            correlated = tuple(
                record
                for kind in sorted(correlated_by_kind)
                for record in correlated_by_kind[kind]
            )
            return tuple(market) + correlated

        except RuntimeError as exc:
            transient_source_races = (
                "Source changed after descriptor creation.",
                "Historical ingestion mutated its source.",
            )
            if not any(marker in str(exc) for marker in transient_source_races):
                raise

            last_error = exc

    raise RuntimeError(
        "Foundry evidence could not stabilize "
        f"after {max_attempts} read attempts."
    ) from last_error
# PHASE24_STABLE_EVIDENCE_RETRY_END


def _bound_runtime_state(state: dict[str, Any]) -> dict[str, int]:
    """Keep live Foundry JSON state bounded without touching source evidence."""
    limit = int(os.environ.get(
        "FOUNDRY_MAX_RUNTIME_OPPORTUNITIES",
        str(DEFAULT_MAX_RUNTIME_OPPORTUNITIES),
    ))
    if limit < 120:
        raise ValueError("FOUNDRY_MAX_RUNTIME_OPPORTUNITIES must be >= 120")

    opportunities = state.get("opportunities", {})
    if isinstance(opportunities, dict) and len(opportunities) > limit:
        ordered = sorted(
            opportunities.items(),
            key=lambda item: (
                str((item[1] or {}).get("observed_at") or ""),
                item[0],
            ),
        )
        state["opportunities"] = dict(ordered[-limit:])

    for candidate in (state.get("candidates", {}) or {}).values():
        if not isinstance(candidate, dict):
            continue

        outcomes = candidate.get("outcomes", {})
        if isinstance(outcomes, dict) and len(outcomes) > limit:
            ordered = sorted(
                outcomes.items(),
                key=lambda item: (
                    str((item[1] or {}).get("timestamp") or ""),
                    item[0],
                ),
            )
            candidate["outcomes"] = dict(ordered[-limit:])

        retained = set(candidate.get("outcomes", {}))
        for key in ("training_opportunity_ids", "forward_opportunity_ids"):
            values = [str(x) for x in candidate.get(key, []) if x]
            if len(values) > limit:
                values = values[-limit:]
            candidate[key] = values
            retained.update(values)

        fingerprints = candidate.get("opportunity_fingerprints", {})
        if isinstance(fingerprints, dict) and len(fingerprints) > limit:
            preferred = {
                key: fingerprints[key]
                for key in retained
                if key in fingerprints
            }
            if len(preferred) < limit:
                for key in reversed(list(fingerprints)):
                    if key not in preferred:
                        preferred[key] = fingerprints[key]
                    if len(preferred) >= limit:
                        break
            candidate["opportunity_fingerprints"] = dict(
                list(preferred.items())[:limit]
            )

    return {
        "runtime_opportunities": len(state.get("opportunities", {}) or {}),
        "candidate_count": len(state.get("candidates", {}) or {}),
        "runtime_limit": limit,
    }


def run_live_research_cycle(
    *,
    evidence_root: str | Path,
    store_path: Path,
    checkpoint_path: Path,
    runtime_state_path: Path,
    generation: int,
    target_active_population: int,
    plan: Any | None = None,
) -> dict[str, Any]:
    if AUTOMATIC_PRODUCTION_PROMOTION:
        raise RuntimeError(
            "automatic production promotion must remain disabled"
        )

    if PRODUCTION_RUNTIME_CONNECTED:
        raise RuntimeError(
            "Foundry research must remain isolated from production runtime"
        )

    if WALLET_AUTHORITY or REAL_MONEY_EXECUTION_AUTHORITY:
        raise RuntimeError(
            "Foundry research cannot have wallet/real-money authority"
        )

    plan = plan or build_research_swarm(
        generation=generation,
        target_active_population=target_active_population,
    )

    errors = validate_research_swarm(plan)

    if errors:
        raise ValueError(
            "invalid live Foundry swarm: "
            + ", ".join(errors)
        )

    # Keep at most five proven leaderboard strategies alive across generation
    # rollover. Current-generation search remains unchanged; these elites only
    # receive new, previously unseen forward opportunities. If an elite drops
    # out of the Top 5 on a later cycle it is no longer evaluated, while its
    # persisted history remains intact.
    current_candidates = tuple(plan.candidates)
    store_snapshot = load_store(store_path).get("strategies", {})
    measured = []
    for record in store_snapshot.values():
        if not isinstance(record, dict):
            continue
        if str(record.get("status") or "") not in ACTIVE_LIFECYCLE_STATUSES:
            continue
        performance = record.get("performance") or {}
        executed = int(performance.get("executed_trades") or 0)
        if executed <= 0:
            continue
        wins = int(performance.get("wins") or 0)
        losses = int(performance.get("losses") or 0)
        decided = wins + losses
        measured.append((
            float(performance.get("total_net_pnl_usd") or 0.0),
            (wins / decided * 100.0) if decided else 0.0,
            float(performance.get("expectancy_usd") or 0.0),
            float(performance.get("profit_factor") or 0.0),
            str(record.get("strategy_id") or ""),
        ))
    measured.sort(reverse=True)
    elite_ids = [row[-1] for row in measured[:5] if row[-1]]
    current_ids = {candidate.candidate_id for candidate in current_candidates}
    elite_candidates = []
    generations = set()
    for candidate_id in elite_ids:
        if candidate_id in current_ids:
            continue
        try:
            marker = candidate_id.split("_", 2)[1]
            generations.add(int(marker[1:]))
        except (IndexError, ValueError):
            continue
    for elite_generation in sorted(generations):
        historical_plan = build_research_swarm(
            generation=elite_generation,
            target_active_population=target_active_population,
        )
        by_id = {candidate.candidate_id: candidate for candidate in historical_plan.candidates}
        for candidate_id in elite_ids:
            candidate = by_id.get(candidate_id)
            if candidate is not None and candidate_id not in current_ids:
                elite_candidates.append(candidate)
    if elite_candidates:
        plan = replace(
            plan,
            candidates=current_candidates + tuple(elite_candidates[:5]),
            target_active_population=len(current_candidates) + min(5, len(elite_candidates)),
        )

    state = _load_json(
        runtime_state_path,
        _empty_state(),
    )

    if state.get("version") != STATE_VERSION:
        raise ValueError(
            "Foundry live research state version mismatch"
        )

    for candidate in plan.candidates:
        _candidate_state(
            state,
            candidate,
        )

    evidence = _load_stable_evidence(
        evidence_root
    )

    reconstruction = reconstruct_opportunities(
        evidence
    )

    contexts = build_contexts_from_reconstruction(
        reconstruction
    )

    context_by_id = {
        context.opportunity_id:
            context
        for context in contexts
    }

    opportunity_by_id = {
        opportunity.opportunity_id:
            opportunity
        for opportunity
        in reconstruction.opportunities
    }

    # Reuse the bounded, internally consistent evidence/reconstruction view
    # already loaded for this live cycle. Calling prepare_research_batch() here
    # would rediscover and materialize the complete canonical evidence corpus a
    # second time, defeating FOUNDRY_MAX_MARKET_EVIDENCE_RECORDS and causing
    # production memory spikes near the 1 GB container limit.
    source_snapshot_fingerprint = hashlib.sha256(
        json.dumps(
            sorted({record.source_path for record in evidence}),
            separators=(",", ":"),
            ensure_ascii=True,
        ).encode("utf-8")
    ).hexdigest()
    batch = prepare_batch_from_reconstruction(
        reconstruction,
        checkpoint_path=checkpoint_path,
        source_snapshot_fingerprint=source_snapshot_fingerprint,
        evidence_ids=tuple(record.evidence_id for record in evidence),
    )

    # Candidate decisions must be consumed by immutable decision-time
    # opportunity identity. The research-pipeline fingerprint also includes
    # linked bundle evidence, which legitimately changes as later outcomes
    # arrive; using it here made Foundry replay the same opportunities forever.
    all_fingerprints = {
        opportunity.opportunity_id: _decision_fingerprint(opportunity)
        for opportunity in reconstruction.opportunities
    }

    paths = _market_paths(
        evidence,
        reconstruction.opportunities,
        horizon_seconds=int(
            os.environ.get(
                "FOUNDRY_RESEARCH_PATH_HORIZON_SECONDS",
                DEFAULT_PATH_HORIZON_SECONDS,
            )
        ),
    )

    work_ids: list[str] = []

    for opportunity in reconstruction.opportunities:
        opportunity_id = opportunity.opportunity_id
        fingerprint = all_fingerprints.get(
            opportunity_id
        )

        if not fingerprint:
            continue

        # Do not consume/fingerprint an opportunity before there is enough
        # subsequent market path to simulate an entry and exit. It remains
        # pending and becomes eligible automatically once a second bar exists.
        if len(paths.get(opportunity_id, ())) < 2:
            continue

        needs_work = False

        for candidate in plan.candidates:
            candidate_state = _candidate_state(
                state,
                candidate,
            )

            previous = (
                candidate_state
                .get(
                    "opportunity_fingerprints",
                    {},
                )
                .get(
                    opportunity_id
                )
            )

            if previous != fingerprint:
                needs_work = True
                break

        if needs_work:
            work_ids.append(
                opportunity_id
            )

    # Live Foundry is intentionally bounded to a small number of
    # opportunities per cycle. Prioritize the newest unprocessed opportunity
    # so the active swarm actually evaluates current forward evidence instead
    # of spending weeks draining the oldest historical backlog first.
    # This ordering uses observation time only; it does not inspect outcomes,
    # scores, or future prices.
    work_ids.sort(
        key=lambda opportunity_id: (
            str(
                opportunity_by_id[
                    opportunity_id
                ].observed_at
            ),
            opportunity_id,
        ),
        reverse=True,
    )

    max_work = int(
        os.environ.get(
            "FOUNDRY_RESEARCH_MAX_OPPORTUNITIES_PER_CYCLE",
            DEFAULT_MAX_OPPORTUNITIES_PER_CYCLE,
        )
    )

    if max_work < 1:
        raise ValueError(
            "FOUNDRY_RESEARCH_MAX_OPPORTUNITIES_PER_CYCLE must be positive"
        )

    selected_work = work_ids[
        :max_work
    ]

    # Keep backlog progress while reserving bounded opportunity capacity for
    # carried Top-5 leaders. The old global probe stopped as soon as *any*
    # candidate had an enterable closed replay; new-generation candidates
    # could therefore satisfy the probe forever while an older Top-5 leader
    # received only REJECT/WAIT opportunities and appeared frozen.
    #
    # This scheduler never forces an ENTER. It only searches decision-time
    # evidence for a real opportunity the candidate itself chooses to ENTER,
    # and requires a closable counterfactual path before reserving it.
    entry_probe_lookahead = max(
        max_work,
        int(os.environ.get("FOUNDRY_ENTRY_PROBE_LOOKAHEAD", "80")),
    )
    carried_ids = {
        candidate.candidate_id
        for candidate in elite_candidates[:5]
    }
    unresolved_carried = set(carried_ids)
    generic_entry_reserved = False

    if work_ids:
        selected_set = set(selected_work)

        # A carried leader must continue accumulating genuinely new forward
        # evidence even when it has no ENTER setup in the bounded lookahead.
        # Reserve at most one unseen opportunity per carried candidate. This
        # advances REJECT/WAIT evidence honestly; it does not fabricate trades.
        for carried_candidate in elite_candidates[:5]:
            carried_state = _candidate_state(state, carried_candidate)
            fingerprints = carried_state.get("opportunity_fingerprints", {})
            for opportunity_id in work_ids:
                if opportunity_id in selected_set:
                    continue
                if fingerprints.get(opportunity_id) == all_fingerprints.get(opportunity_id):
                    continue
                selected_work.append(opportunity_id)
                selected_set.add(opportunity_id)
                break

        candidate_lookup = {
            candidate.candidate_id: candidate
            for candidate in plan.candidates
        }
        for probe_id in work_ids[max_work:entry_probe_lookahead]:
            if generic_entry_reserved and not unresolved_carried:
                break
            if probe_id in selected_set:
                continue

            probe_context = context_by_id.get(probe_id)
            probe_opportunity = opportunity_by_id.get(probe_id)
            probe_path = paths.get(probe_id, ())
            if probe_context is None or probe_opportunity is None:
                continue
            if len(probe_path) < 2:
                continue

            entry_liquidity = float(
                getattr(probe_path[0], "liquidity_usd", 0.0)
            )
            if entry_liquidity < ExecutionAssumptions().minimum_liquidity_usd:
                continue

            probe_snapshot = _snapshot_from_context(probe_context)
            probe_batch = evaluate_swarm_on_opportunity(
                plan,
                probe_snapshot,
            )
            reserve_probe = False

            for probe_eval in probe_batch.candidate_evaluations:
                if probe_eval.action != "ENTER":
                    continue
                candidate_id = probe_eval.candidate_id
                if (
                    generic_entry_reserved
                    and candidate_id not in unresolved_carried
                ):
                    continue

                probe_candidate = candidate_lookup.get(candidate_id)
                if probe_candidate is None:
                    continue
                probe_exit = _exit_plan(probe_candidate)
                if probe_exit is None:
                    continue

                try:
                    probe_outcome = replay_counterfactual(
                        opportunity_id=probe_opportunity.opportunity_id,
                        correlation_group_id=probe_opportunity.correlation_group_id,
                        evaluation_id=probe_eval.evaluation_id,
                        strategy_id=candidate_id,
                        ruleset_fingerprint=probe_eval.ruleset_fingerprint,
                        decision=probe_eval.action,
                        position_size_usd=_position_size(
                            probe_candidate,
                            probe_snapshot,
                        ),
                        path=probe_path,
                        exit_plan=probe_exit,
                        assumptions=ExecutionAssumptions(),
                    )
                except Exception:
                    continue

                if getattr(probe_outcome, "status", None) != "closed":
                    continue

                if not generic_entry_reserved:
                    generic_entry_reserved = True
                    reserve_probe = True
                if candidate_id in unresolved_carried:
                    unresolved_carried.discard(candidate_id)
                    reserve_probe = True

            if reserve_probe:
                selected_work.append(probe_id)
                selected_set.add(probe_id)


    candidate_by_id = {
        candidate.candidate_id:
            candidate
        for candidate
        in plan.candidates
    }

    evaluated_opportunities = 0
    candidate_evaluations = 0
    counterfactual_outcomes = 0
    closed_counterfactual_trades = 0
    cycle_action_counts = {"ENTER": 0, "WAIT": 0, "REJECT": 0}
    candidate_cycle_stats = {
        candidate.candidate_id: {
            "evaluations": 0,
            "ENTER": 0,
            "WAIT": 0,
            "REJECT": 0,
            "outcomes": 0,
            "closed_trades": 0,
        }
        for candidate in plan.candidates
    }
    cycle_missing_features: dict[str, int] = {}
    cycle_rejection_reasons: dict[str, int] = {}

    for opportunity_id in selected_work:
        opportunity = opportunity_by_id.get(
            opportunity_id
        )

        context = context_by_id.get(
            opportunity_id
        )

        fingerprint = all_fingerprints.get(
            opportunity_id
        )

        if (
            opportunity is None
            or context is None
            or fingerprint is None
        ):
            continue

        snapshot = _snapshot_from_context(
            context
        )

        evaluation_batch = (
            evaluate_swarm_on_opportunity(
                plan,
                snapshot,
            )
        )

        path = paths.get(
            opportunity_id,
            (),
        )

        evaluation_map: dict[
            str,
            dict[str, Any]
        ] = {}

        for evaluation in (
            evaluation_batch
            .candidate_evaluations
        ):
            candidate = candidate_by_id.get(
                evaluation.candidate_id
            )

            if candidate is None:
                continue

            candidate_state = _candidate_state(
                state,
                candidate,
            )

            previous_fingerprint = (
                candidate_state
                .get(
                    "opportunity_fingerprints",
                    {},
                )
                .get(
                    opportunity_id
                )
            )

            if previous_fingerprint == fingerprint:
                continue

            created_at = _parse_time(
                candidate_state.get(
                    "created_at"
                )
            )

            observed_at = _parse_time(
                opportunity.observed_at
            )

            scope = (
                "forward"
                if (
                    created_at is not None
                    and observed_at is not None
                    and observed_at > created_at
                )
                else "training"
            )

            scope_key = (
                "forward_opportunity_ids"
                if scope == "forward"
                else "training_opportunity_ids"
            )

            ids = set(
                candidate_state.get(
                    scope_key,
                    [],
                )
            )

            ids.add(
                opportunity_id
            )

            candidate_state[
                scope_key
            ] = sorted(ids)

            action_counts = (
                candidate_state
                .setdefault(
                    "action_counts",
                    {
                        "ENTER": 0,
                        "WAIT": 0,
                        "REJECT": 0,
                    },
                )
            )

            action_counts[
                evaluation.action
            ] = (
                int(
                    action_counts.get(
                        evaluation.action,
                        0,
                    )
                )
                + 1
            )
            cycle_action_counts[evaluation.action] = (
                cycle_action_counts.get(evaluation.action, 0) + 1
            )
            per_candidate = candidate_cycle_stats[evaluation.candidate_id]
            per_candidate["evaluations"] += 1
            per_candidate[evaluation.action] += 1
            for feature_name in evaluation.missing_required_features:
                cycle_missing_features[feature_name] = (
                    cycle_missing_features.get(feature_name, 0) + 1
                )
            for reason in evaluation.reasons:
                if reason != "all_candidate_entry_gates_passed":
                    cycle_rejection_reasons[reason] = (
                        cycle_rejection_reasons.get(reason, 0) + 1
                    )

            candidate_state.setdefault(
                "opportunity_fingerprints",
                {},
            )[
                opportunity_id
            ] = fingerprint

            evaluation_map[
                evaluation.candidate_id
            ] = {
                "evaluation_id":
                    evaluation.evaluation_id,
                "action":
                    evaluation.action,
                "ruleset_fingerprint":
                    evaluation.ruleset_fingerprint,
            }

            candidate_evaluations += 1

            if len(path) < 2:
                # Do not consume an ENTER evaluation until a forward market
                # path exists.  The decision is valid, but without at least
                # two observed bars there is nothing the counterfactual
                # execution engine can close or score.  Leaving the
                # fingerprint unconsumed lets a later cycle replay the same
                # decision once post-decision evidence arrives.
                if evaluation.action == "ENTER":
                    candidate_state.setdefault(
                        "opportunity_fingerprints",
                        {},
                    ).pop(opportunity_id, None)
                    ids.discard(opportunity_id)
                    candidate_state[scope_key] = sorted(ids)
                    action_counts[evaluation.action] = max(
                        0,
                        int(action_counts.get(evaluation.action, 0)) - 1,
                    )
                    cycle_action_counts[evaluation.action] = max(
                        0,
                        int(cycle_action_counts.get(evaluation.action, 0)) - 1,
                    )
                    per_candidate = candidate_cycle_stats[evaluation.candidate_id]
                    per_candidate["evaluations"] = max(0, per_candidate["evaluations"] - 1)
                    per_candidate[evaluation.action] = max(
                        0,
                        per_candidate[evaluation.action] - 1,
                    )
                    evaluation_map.pop(evaluation.candidate_id, None)
                    candidate_evaluations = max(0, candidate_evaluations - 1)
                continue

            exit_plan = _exit_plan(
                candidate
            )

            if exit_plan is None:
                continue

            try:
                outcome = replay_counterfactual(
                    opportunity_id=(
                        opportunity.opportunity_id
                    ),
                    correlation_group_id=(
                        opportunity.correlation_group_id
                    ),
                    evaluation_id=(
                        evaluation.evaluation_id
                    ),
                    strategy_id=(
                        candidate.candidate_id
                    ),
                    ruleset_fingerprint=(
                        evaluation.ruleset_fingerprint
                    ),
                    decision=(
                        evaluation.action
                    ),
                    position_size_usd=(
                        _position_size(
                            candidate,
                            snapshot,
                        )
                    ),
                    path=path,
                    exit_plan=exit_plan,
                    assumptions=ExecutionAssumptions(),
                )

            except Exception:
                continue

            candidate_state.setdefault(
                "outcomes",
                {},
            )[
                opportunity_id
            ] = _compact_outcome(
                outcome,
                timestamp=(
                    opportunity.observed_at
                ),
                scope=scope,
            )

            counterfactual_outcomes += 1
            per_candidate = candidate_cycle_stats[evaluation.candidate_id]
            per_candidate["outcomes"] += 1
            if getattr(outcome, "status", None) == "closed":
                closed_counterfactual_trades += 1
                per_candidate["closed_trades"] += 1

        state.setdefault(
            "opportunities",
            {},
        )[
            opportunity_id
        ] = {
            "opportunity_id":
                opportunity_id,
            "fingerprint":
                fingerprint,
            "observed_at":
                opportunity.observed_at,
            "correlation_group_id":
                opportunity.correlation_group_id,
            "token_address":
                opportunity.token_address,
            "path_available":
                len(path) >= 2,
            "path_bar_count":
                len(path),
            "evaluation_count":
                len(evaluation_map),
        }

        evaluated_opportunities += 1

    performance_by_id: dict[
        str,
        dict[str, Any] | None,
    ] = {}

    for candidate in plan.candidates:
        candidate_state = _candidate_state(
            state,
            candidate,
        )

        outcomes = list(
            candidate_state
            .get(
                "outcomes",
                {},
            )
            .values()
        )

        training_rows = [
            row
            for row in outcomes
            if row.get("scope")
            == "training"
        ]

        # Keep a leakage-safe rolling sealed holdout while allowing older
        # forward evidence to mature into the walk-forward development set.
        # The newest 10 distinct forward opportunities are never used by
        # walk-forward validation in the same cycle.
        forward_rows = [
            row
            for row in outcomes
            if row.get("scope")
            == "forward"
        ]
        ordered_forward_ids = []
        seen_forward_ids = set()
        for row in sorted(
            forward_rows,
            key=lambda item: (
                str(item.get("timestamp") or item.get("observed_at") or ""),
                str(item.get("opportunity_id") or ""),
            ),
        ):
            opportunity_id = str(row.get("opportunity_id") or "")
            if opportunity_id and opportunity_id not in seen_forward_ids:
                seen_forward_ids.add(opportunity_id)
                ordered_forward_ids.append(opportunity_id)

        sealed_ids = set(ordered_forward_ids[-10:])
        sealed_forward_rows = [
            row
            for row in forward_rows
            if str(row.get("opportunity_id") or "") in sealed_ids
        ]
        matured_forward_rows = [
            row
            for row in forward_rows
            if str(row.get("opportunity_id") or "") not in sealed_ids
        ]
        walk_forward_rows = training_rows + matured_forward_rows

        performance = _performance(
            training_rows,
            candidate.candidate_id,
        )

        performance_by_id[
            candidate.candidate_id
        ] = performance

        candidate_state[
            "performance"
        ] = performance

        candidate_state[
            "walk_forward_pass_rate"
        ] = _walk_forward_pass_rate(
            walk_forward_rows,
            candidate.candidate_id,
        )

        sealed_pass, sealed_count = (
            _sealed_forward_pass(
                walk_forward_rows,
                sealed_forward_rows,
                candidate.candidate_id,
            )
        )

        candidate_state[
            "sealed_forward_pass"
        ] = sealed_pass

        candidate_state[
            "sealed_forward_opportunities"
        ] = sealed_count

    for candidate in plan.candidates:
        candidate_state = _candidate_state(
            state,
            candidate,
        )

        # Robustness needs same-island neighbors, but carried Top-5
        # strategies intentionally do not keep every historical neighbor live.
        # Reconstruct the candidate's generation only for this bounded scoring
        # calculation and use persisted qualification evidence for neighbors.
        robustness_plan = plan
        robustness_performance = dict(performance_by_id)
        try:
            # The 20-member live swarm is spread across 15 specialist islands,
            # so one generation cannot supply the >=3 same-family neighbors
            # required for robustness. Reconstruct a bounded window of nearby
            # generations and use only persisted measured performance from
            # those real candidates. No synthetic outcomes and no extra live
            # trading are introduced.
            from types import SimpleNamespace
            local_candidates = [candidate]
            seen_neighbor_ids = {candidate.candidate_id}
            for neighbor_generation in range(
                max(0, int(candidate.generation) - 4),
                int(candidate.generation) + 5,
            ):
                historical_plan = build_research_swarm(
                    generation=neighbor_generation,
                    target_active_population=target_active_population,
                )
                for neighbor in historical_plan.candidates:
                    if neighbor.family != candidate.family:
                        continue
                    if neighbor.candidate_id in seen_neighbor_ids:
                        continue
                    stored = store_snapshot.get(neighbor.candidate_id) or {}
                    evidence_payload = stored.get("qualification") or {}
                    if not evidence_payload:
                        continue
                    local_candidates.append(neighbor)
                    seen_neighbor_ids.add(neighbor.candidate_id)
                    robustness_performance[neighbor.candidate_id] = {
                        "expectancy_usd": evidence_payload.get("expectancy_usd"),
                        "profit_factor": evidence_payload.get("profit_factor"),
                        "max_drawdown_pct": evidence_payload.get("max_drawdown_pct"),
                    }
            robustness_plan = SimpleNamespace(
                candidates=tuple(local_candidates)
            )
        except (IndexError, ValueError, TypeError):
            pass

        candidate_state[
            "parameter_robustness"
        ] = _parameter_robustness(
            candidate,
            robustness_plan,
            robustness_performance,
        )

    store = load_store(
        store_path
    )

    strategies = store.setdefault(
        "strategies",
        {},
    )

    validation_count = 0
    sealed_count = 0
    qualified_count = 0
    rejected_count = 0

    current_generation_records = []

    for candidate in plan.candidates:
        candidate_state = _candidate_state(
            state,
            candidate,
        )

        record = strategies.get(
            candidate.candidate_id
        )

        if not isinstance(record, dict):
            continue

        current_generation_records.append(
            record
        )

        outcomes = list(
            candidate_state
            .get(
                "outcomes",
                {},
            )
            .values()
        )

        training_rows = [
            row
            for row in outcomes
            if row.get("scope")
            == "training"
        ]

        performance = (
            candidate_state.get(
                "performance"
            )
            or {}
        )

        independent = len(
            set(
                candidate_state.get(
                    "training_opportunity_ids",
                    [],
                )
            )
        )

        executed = int(
            performance.get(
                "executed_trades",
                0,
            )
            or 0
        )

        expectancy = _number(
            performance.get(
                "expectancy_usd"
            )
        ) or 0.0

        profit_factor = _number(
            performance.get(
                "profit_factor"
            )
        )

        drawdown = _number(
            performance.get(
                "max_drawdown_pct"
            )
        )

        consistency = _number(
            performance.get(
                "consistency_score"
            )
        ) or 0.0

        walk_forward = float(
            candidate_state.get(
                "walk_forward_pass_rate",
                0.0,
            )
            or 0.0
        )

        robustness = float(
            candidate_state.get(
                "parameter_robustness",
                0.0,
            )
            or 0.0
        )

        sealed_forward_pass = bool(
            candidate_state.get(
                "sealed_forward_pass",
                False,
            )
        )

        status = str(
            record.get("status")
            or "PROMISING"
        )

        if (
            status == "PROMISING"
            and independent >= 30
            and executed >= 10
        ):
            _transition(
                record,
                "VALIDATION",
            )
            status = "VALIDATION"

        base_validation_pass = (
            independent >= 30
            and executed >= 10
            and expectancy > 0
            and profit_factor is not None
            and profit_factor >= 1.1
            and drawdown is not None
            and drawdown <= 30.0
            and consistency >= 0.5
            and walk_forward >= 0.6
            and robustness >= 0.6
        )

        if (
            status == "VALIDATION"
            and base_validation_pass
        ):
            _transition(
                record,
                "SEALED_TESTING",
            )
            status = "SEALED_TESTING"

        stress_pass_rate = 0.0

        if status == "SEALED_TESTING":
            stress_pass_rate = (
                _stress_pass_rate(
                    training_rows,
                    candidate.candidate_id,
                )
            )

        candidate_state[
            "stress_pass_rate"
        ] = stress_pass_rate

        qualification_evidence = {
            "expectancy_usd":
                expectancy,
            "profit_factor":
                profit_factor,
            "max_drawdown_pct":
                drawdown,
            "consistency_score":
                consistency,
            "independent_opportunities":
                independent,
            "executed_trades":
                executed,
            "walk_forward_pass_rate":
                walk_forward,
            "sealed_forward_pass":
                sealed_forward_pass,
            "sealed_forward_opportunities":
                int(
                    candidate_state.get(
                        "sealed_forward_opportunities",
                        0,
                    )
                    or 0
                ),
            "stress_pass_rate":
                stress_pass_rate,
            "parameter_robustness":
                robustness,
            "research_only":
                True,
            "production_authority":
                False,
            "automatic_production_promotion":
                False,
            "wallet_authority":
                False,
            "real_money_execution_authority":
                False,
        }

        qualification = qualify_strategy(
            candidate.candidate_id,
            qualification_evidence,
        )

        qualification_payload = {
            **qualification_evidence,
            **qualification.to_dict(),
        }

        candidate_state[
            "qualification"
        ] = qualification_payload

        record[
            "qualification"
        ] = _safe_value(
            qualification_payload
        )

        # Persist live research performance for Strategy HQ across both
        # training and forward evidence. Qualification continues to use the
        # training-only 'performance' computed above, so showing forward
        # closed trades cannot weaken or bypass any lifecycle gate.
        #
        # This distinction matters for a continuously running Foundry:
        # observations arriving after candidate creation are correctly marked
        # forward evidence. Those trades still belong to the candidate and
        # must be visible on its dashboard row even though they are not
        # allowed to train/qualify it.
        display_performance = _performance(
            outcomes,
            candidate.candidate_id,
        ) or {}
        total_fees_usd = sum(
            float(_number(row.get("total_fees_usd")) or 0.0)
            for row in outcomes
            if row.get("status") == "closed"
        )
        record["performance"] = _safe_value({
            **display_performance,
            "total_fees_usd": total_fees_usd,
        })

        record[
            "evidence_fingerprint"
        ] = _stable_hash(
            qualification_payload
        )

        record[
            "updated_at"
        ] = _utc_now()

        if (
            status == "SEALED_TESTING"
            and qualification.qualified
        ):
            _transition(
                record,
                "QUALIFIED",
            )
            status = "QUALIFIED"

        clearly_failed = (
            independent >= 60
            and executed >= 20
            and (
                expectancy <= 0
                or (
                    profit_factor is not None
                    and profit_factor < 0.9
                )
            )
        )

        if (
            clearly_failed
            and status
            in {
                "PROMISING",
                "VALIDATION",
                "SEALED_TESTING",
            }
        ):
            _transition(
                record,
                "REJECTED",
            )
            status = "REJECTED"

        if status == "VALIDATION":
            validation_count += 1

        elif status == "SEALED_TESTING":
            sealed_count += 1

        elif status == "QUALIFIED":
            qualified_count += 1

        elif status == "REJECTED":
            rejected_count += 1

    store["version"] = store.get(
        "version",
        "phase24_foundry_strategy_store_v1",
    )

    _atomic_write(
        store_path,
        store,
    )

    all_current_have_mature_evidence = (
        bool(current_candidates)
        and all(
            len(
                set(
                    _candidate_state(
                        state,
                        candidate,
                    ).get(
                        "training_opportunity_ids",
                        [],
                    )
                )
            )
            >= 60
            for candidate
            in current_candidates
        )
    )

    # Generation advancement must scale with the active population.
    # The previous hard minimum of 30 rejected candidates made advancement
    # mathematically impossible when production intentionally runs a bounded
    # 20-candidate swarm. Require a majority of the current generation instead.
    rejection_quorum = max(
        1,
        (len(current_candidates) + 1) // 2,
    )

    current_rejected_count = sum(
        1
        for candidate in current_candidates
        if str((strategies.get(candidate.candidate_id) or {}).get("status") or "") == "REJECTED"
    )

    generation_advance_ready = (
        all_current_have_mature_evidence
        and current_rejected_count >= rejection_quorum
    )

    lifecycle_counts: dict[str, int] = {}

    for record in strategies.values():
        status = str(
            record.get("status")
            or "UNKNOWN"
        )

        lifecycle_counts[
            status
        ] = (
            lifecycle_counts.get(
                status,
                0,
            )
            + 1
        )

    telemetry = {
        "version": VERSION,
        "status": "READY",
        "research_only": True,
        "pipeline_active": True,
        "generation": generation,
        "candidate_population":
            len(current_candidates),
        "carry_forward_candidate_count":
            len(elite_candidates[:5]),
        "carry_forward_candidate_ids":
            [candidate.candidate_id for candidate in elite_candidates[:5]],
        "source_count":
            len({
                    record.source_hash
                    for record in evidence
                    if record.source_hash
                }),
        "evidence_record_count":
            len(evidence),
        "independent_opportunities":
            len(
                reconstruction.opportunities
            ),
        "unresolved_evidence":
            len(
                reconstruction.unresolved
            ),
        "work_backlog":
            max(
                0,
                len(work_ids)
                - len(selected_work),
            ),
        "opportunities_processed_this_cycle":
            evaluated_opportunities,
        "selected_opportunity_ids_this_cycle":
            list(selected_work),
        "selected_opportunity_times_this_cycle": [
            str(opportunity_by_id[item].observed_at)
            for item in selected_work
            if item in opportunity_by_id
        ],
        "candidate_evaluations_this_cycle":
            candidate_evaluations,
        "counterfactual_outcomes_this_cycle":
            counterfactual_outcomes,
        "closed_counterfactual_trades_this_cycle":
            closed_counterfactual_trades,
        "candidate_actions_this_cycle":
            cycle_action_counts,
        "candidate_cycle_stats":
            candidate_cycle_stats,
        "missing_features_this_cycle":
            dict(sorted(cycle_missing_features.items())),
        "rejection_reasons_this_cycle":
            dict(sorted(cycle_rejection_reasons.items())),
        "market_paths_available":
            len(paths),
        "validation_candidates":
            validation_count,
        "sealed_testing_candidates":
            sealed_count,
        "qualified_candidates":
            qualified_count,
        "rejected_candidates":
            rejected_count,
        "lifecycle_counts":
            lifecycle_counts,
        "generation_advance_ready":
            generation_advance_ready,
        "next_generation":
            (
                generation + 1
                if generation_advance_ready
                else generation
            ),
        "automatic_production_promotion":
            False,
        "production_runtime_connected":
            False,
        "wallet_authority":
            False,
        "real_money_execution_authority":
            False,
        "updated_at":
            _utc_now(),
    }

    state["cycle_count"] = (
        int(
            state.get(
                "cycle_count",
                0,
            )
        )
        + 1
    )

    state["updated_at"] = (
        telemetry["updated_at"]
    )

    state["last_telemetry"] = (
        telemetry
    )

    bounded_state = _bound_runtime_state(state)
    telemetry["bounded_state"] = bounded_state
    state["last_telemetry"] = telemetry

    _atomic_write(
        runtime_state_path,
        state,
    )

    # Commit the canonical evidence cursor only after
    # candidate research state has been durably persisted.
    commit_pipeline_batch(
        checkpoint_path,
        batch,
    )

    return telemetry