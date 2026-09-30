"""Phase 23 continuous strategy evolution engine.

Research-only shadow simulation. It has no wallet, no funding authority, no live
execution authority, and no automatic production-promotion authority.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import random
import threading
import time
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from python.storage_paths import data_path
from python.strategy_parameter_registry import (
    get_default_strategy_parameters,
    get_parameter_registry,
    validate_strategy_parameters,
)
from python.champion_config_store import (
    build_champion_config,
    load_champion_config,
    replace_champion_config_atomically,
)
from python.rollback_snapshot import append_pre_promotion_rollback_snapshot
from python.promotion_request import evaluate_promotion_request
from python.champion_promotion_transaction import execute_atomic_champion_promotion

VERSION = "phase23_continuous_evolution_v1"
POPULATION = max(8, min(256, int(os.getenv("PHASE23_POPULATION", "64"))))
INTERVAL = max(15, int(os.getenv("PHASE23_INTERVAL_SECONDS", "30")))
POSITION_SIZE_USD = max(1.0, float(os.getenv("PHASE23_POSITION_SIZE_USD", "100")))
MAX_OPEN_PER_STRATEGY = max(1, int(os.getenv("PHASE23_MAX_OPEN_PER_STRATEGY", "12")))
MIN_TRADES_TO_RANK = max(20, int(os.getenv("PHASE23_MIN_TRADES_TO_RANK", "30")))
MIN_WILSON_TO_PROMOTE = float(os.getenv("PHASE23_MIN_WILSON_TO_PROMOTE", "50"))
EVOLVE_EVERY_CLOSED = max(10, int(os.getenv("PHASE23_EVOLVE_EVERY_CLOSED", "40")))
ELITE_FRACTION = min(0.50, max(0.05, float(os.getenv("PHASE23_ELITE_FRACTION", "0.20"))))
STATE_PATH = data_path("phase23_evolution_state.json")
LEADERBOARD_PATH = data_path("phase23_evolution_leaderboard.json")
PROMOTION_HISTORY_PATH = data_path("phase23_manual_promotion_history.json")
ARCHIVE_PATH = data_path("phase23_strategy_archive.json")
SCANNER_STATE_PATH = data_path("scanner_state.json")
CHAMPION_PATH = data_path("champion_config.json")
ROLLBACK_PATH = data_path("rollback_snapshot_history.json")

_lock = threading.RLock()
_started = False


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _num(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _atomic_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    os.replace(temp, path)


def _load_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else deepcopy(default)
    except (OSError, json.JSONDecodeError):
        return deepcopy(default)


def contract() -> dict[str, Any]:
    return {
        "version": VERSION,
        "simulation_only": True,
        "independent_research_bankroll": True,
        "research_bankroll_limit": None,
        "population": POPULATION,
        "scalable_population_max": 256,
        "automatic_production_promotion_allowed": False,
        "manual_user_promotion_required": True,
        "real_money_execution_allowed": False,
        "wallet_authority": False,
        "research_continues_after_promotion": True,
    }


def _registry_bounds() -> dict[str, tuple[float, float, bool]]:
    registry = get_parameter_registry()
    defaults = get_default_strategy_parameters()
    out: dict[str, tuple[float, float, bool]] = {}
    for name, default in defaults.items():
        definition = registry.get(name, {}) if isinstance(registry, dict) else {}
        values = definition.get("allowed_values") or definition.get("choices")
        if isinstance(values, (list, tuple)) and values:
            numeric = [_num(x) for x in values]
            numeric = [x for x in numeric if x is not None]
            if numeric:
                out[name] = (min(numeric), max(numeric), isinstance(default, int) and not isinstance(default, bool))
                continue
        low = _num(definition.get("minimum"))
        if low is None:
            low = _num(definition.get("min"))
        high = _num(definition.get("maximum"))
        if high is None:
            high = _num(definition.get("max"))
        d = float(default)
        if low is None:
            low = max(0.0, d * 0.50)
        if high is None:
            high = max(low + 1.0, d * 1.75)
        out[name] = (low, high, isinstance(default, int) and not isinstance(default, bool))
    return out


def _clamp_parameters(parameters: dict[str, Any]) -> dict[str, Any]:
    defaults = get_default_strategy_parameters()
    bounds = _registry_bounds()
    candidate = dict(defaults)
    for name in defaults:
        if name not in parameters:
            continue
        value = _num(parameters[name])
        if value is None:
            continue
        low, high, integer = bounds[name]
        value = min(high, max(low, value))
        definition = get_parameter_registry().get(name, {})
        step = _num(definition.get("step"))
        if step is not None and step > 0:
            value = low + round((value - low) / step) * step
            value = min(high, max(low, value))
        candidate[name] = int(round(value)) if integer else float(round(value, 6))
    try:
        return validate_strategy_parameters(candidate, require_all=True)
    except Exception:
        return validate_strategy_parameters(defaults, require_all=True)


def _mutate(parameters: dict[str, Any], rng: random.Random) -> dict[str, Any]:
    bounds = _registry_bounds()
    child = dict(parameters)
    names = list(child)
    rng.shuffle(names)
    changes = max(1, min(len(names), 1 + (1 if rng.random() < 0.30 else 0)))
    for name in names[:changes]:
        low, high, integer = bounds[name]
        span = max(1e-9, high - low)
        current = float(child[name])
        value = current + rng.gauss(0.0, span * 0.12)
        value = min(high, max(low, value))
        definition = get_parameter_registry().get(name, {})
        step = _num(definition.get("step"))
        if step is not None and step > 0:
            value = low + round((value - low) / step) * step
            value = min(high, max(low, value))
        child[name] = int(round(value)) if integer else float(round(value, 6))
    return _clamp_parameters(child)


def _recombine(a: dict[str, Any], b: dict[str, Any], rng: random.Random) -> dict[str, Any]:
    child = {name: (a[name] if rng.random() < 0.5 else b.get(name, a[name])) for name in a}
    return _mutate(child, rng)


def _strategy_id(generation: int, index: int, parameters: dict[str, Any]) -> str:
    encoded = json.dumps(parameters, sort_keys=True, separators=(",", ":")).encode()
    return f"g{generation:04d}-s{index:03d}-{hashlib.sha256(encoded).hexdigest()[:8]}"


def _new_strategy(generation: int, index: int, parameters: dict[str, Any]) -> dict[str, Any]:
    return {
        "strategy_id": _strategy_id(generation, index, parameters),
        "generation": generation,
        "parameters": _clamp_parameters(parameters),
        "open_positions": {},
        "closed_trades": 0,
        "wins": 0,
        "gross_profit": 0.0,
        "gross_loss": 0.0,
        "realized_pnl": 0.0,
        "equity_peak": 0.0,
        "max_drawdown": 0.0,
        "created_at": _now(),
        "last_trade_at": None,
        "status": "RESEARCHING",
    }


def _initial_population() -> list[dict[str, Any]]:
    defaults = _clamp_parameters(get_default_strategy_parameters())
    rng = random.Random(230064)
    population = [_new_strategy(0, 0, defaults)]
    for index in range(1, POPULATION):
        population.append(_new_strategy(0, index, _mutate(defaults, rng)))
    return population


def _default_state() -> dict[str, Any]:
    return {
        "version": VERSION,
        "created_at": _now(),
        "updated_at": None,
        "last_cycle_at": None,
        "generation": 0,
        "population": _initial_population(),
        "total_cycles": 0,
        "total_shadow_entries": 0,
        "total_shadow_exits": 0,
        "closed_since_evolution": 0,
        "last_evolution_at": None,
        "last_error": None,
        "simulation_only": True,
        "automatic_production_promotion_allowed": False,
        "real_money_execution_allowed": False,
    }


def _token_list(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [x for x in payload if isinstance(x, dict)]
    if not isinstance(payload, dict):
        return []
    for key in ("tokens", "dashboard_tokens", "scanned_tokens", "latest_tokens", "results"):
        value = payload.get(key)
        if isinstance(value, list):
            return [x for x in value if isinstance(x, dict)]
    for value in payload.values():
        if isinstance(value, list) and value and all(isinstance(x, dict) for x in value):
            return value
    return []


def _first(mapping: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if mapping.get(key) is not None:
            return mapping[key]
    return None


def _market_tokens(path: Path = SCANNER_STATE_PATH) -> list[dict[str, Any]]:
    raw = _load_json(path, {})
    out = []
    for item in _token_list(raw):
        address = _first(item, "address", "token_address", "pair_address", "mint")
        price = _num(_first(item, "price_usd", "current_price", "price"))
        score = _num(_first(item, "score", "strategy_score"))
        if not address or price is None or price <= 0:
            continue
        buys = _num(_first(item, "buys_24h", "buys", "buy_count"))
        sells = _num(_first(item, "sells_24h", "sells", "sell_count"))
        tx = _num(_first(item, "transactions_24h", "transactions", "txns_24h"))
        if tx is None and buys is not None and sells is not None:
            tx = buys + sells
        out.append({
            "address": str(address),
            "symbol": str(_first(item, "symbol", "name") or address)[:40],
            "price": price,
            "score": score,
            "liquidity": _num(_first(item, "liquidity_usd", "liquidity")),
            "volume": _num(_first(item, "volume_24h_usd", "volume_24h", "volume")),
            "transactions": tx,
            "buys": buys,
            "sells": sells,
        })
    return out


def _score_threshold(parameters: dict[str, Any]) -> float:
    return float(parameters.get("score_threshold", 0.0))


def _stop_loss(parameters: dict[str, Any]) -> float:
    return float(parameters.get("stop_loss_pct", 10.0))


def _take_profit(parameters: dict[str, Any]) -> float:
    return float(parameters.get("take_profit_pct", 20.0))


def _wilson_lower(wins: int, trades: int, z: float = 1.959963984540054) -> float:
    if trades <= 0:
        return 0.0
    p = wins / trades
    denominator = 1 + z * z / trades
    center = p + z * z / (2 * trades)
    margin = z * math.sqrt((p * (1 - p) + z * z / (4 * trades)) / trades)
    return max(0.0, (center - margin) / denominator) * 100.0


def _metrics(strategy: dict[str, Any]) -> dict[str, Any]:
    trades = int(strategy.get("closed_trades", 0))
    wins = int(strategy.get("wins", 0))
    gp = float(strategy.get("gross_profit", 0.0))
    gl = float(strategy.get("gross_loss", 0.0))
    pnl = float(strategy.get("realized_pnl", 0.0))
    return {
        "strategy_id": strategy["strategy_id"],
        "generation": strategy["generation"],
        "parameters": deepcopy(strategy["parameters"]),
        "trades": trades,
        "wins": wins,
        "win_rate": (100.0 * wins / trades) if trades else 0.0,
        "wilson_lower_95": _wilson_lower(wins, trades),
        "expectancy": (pnl / trades) if trades else 0.0,
        "profit_factor": (gp / gl) if gl > 0 else (None if gp <= 0 else 999.0),
        "realized_pnl": pnl,
        "max_drawdown": float(strategy.get("max_drawdown", 0.0)),
        "open_positions": len(strategy.get("open_positions", {})),
        "status": strategy.get("status", "RESEARCHING"),
    }


def _rank_key(metric: dict[str, Any]) -> tuple[float, float, float, float, float]:
    enough = 1.0 if metric["trades"] >= MIN_TRADES_TO_RANK else 0.0
    pf = metric["profit_factor"] if metric["profit_factor"] is not None else 0.0
    return (
        enough,
        metric["wilson_lower_95"],
        metric["expectancy"],
        min(float(pf), 999.0),
        -metric["max_drawdown"],
    )


def _leaderboard(state: dict[str, Any]) -> list[dict[str, Any]]:
    board = [_metrics(x) for x in state["population"]]
    board.sort(key=_rank_key, reverse=True)
    for rank, item in enumerate(board[:5], 1):
        item["rank"] = rank
        pf = item["profit_factor"]
        item["promotion_eligible"] = (
            item["trades"] >= MIN_TRADES_TO_RANK
            and item["wilson_lower_95"] >= MIN_WILSON_TO_PROMOTE
            and item["expectancy"] > 0
            and pf is not None
            and float(pf) > 1.0
        )
    return board[:5]


def _close_position(strategy: dict[str, Any], address: str, price: float, reason: str) -> None:
    position = strategy["open_positions"].pop(address)
    entry = float(position["entry_price"])
    pnl_pct = ((price - entry) / entry) * 100.0
    pnl = POSITION_SIZE_USD * pnl_pct / 100.0
    strategy["closed_trades"] += 1
    if pnl > 0:
        strategy["wins"] += 1
        strategy["gross_profit"] += pnl
    elif pnl < 0:
        strategy["gross_loss"] += abs(pnl)
    strategy["realized_pnl"] += pnl
    strategy["equity_peak"] = max(float(strategy["equity_peak"]), float(strategy["realized_pnl"]))
    strategy["max_drawdown"] = max(
        float(strategy["max_drawdown"]),
        float(strategy["equity_peak"]) - float(strategy["realized_pnl"]),
    )
    strategy["last_trade_at"] = _now()
    strategy["last_exit_reason"] = reason


def _step_strategy(strategy: dict[str, Any], tokens: list[dict[str, Any]]) -> tuple[int, int]:
    by_address = {x["address"]: x for x in tokens}
    exits = 0
    entries = 0
    sl = _stop_loss(strategy["parameters"])
    tp = _take_profit(strategy["parameters"])
    for address in list(strategy["open_positions"]):
        token = by_address.get(address)
        if token is None:
            continue
        entry = float(strategy["open_positions"][address]["entry_price"])
        change = ((token["price"] - entry) / entry) * 100.0
        if change <= -sl:
            _close_position(strategy, address, token["price"], "STOP_LOSS")
            exits += 1
        elif change >= tp:
            _close_position(strategy, address, token["price"], "TAKE_PROFIT")
            exits += 1
    threshold = _score_threshold(strategy["parameters"])
    if len(strategy["open_positions"]) < MAX_OPEN_PER_STRATEGY:
        for token in tokens:
            if len(strategy["open_positions"]) >= MAX_OPEN_PER_STRATEGY:
                break
            if token["address"] in strategy["open_positions"]:
                continue
            if token["score"] is None or token["score"] < threshold:
                continue
            strategy["open_positions"][token["address"]] = {
                "symbol": token["symbol"],
                "entry_price": token["price"],
                "opened_at": _now(),
                "score": token["score"],
                "position_size_usd": POSITION_SIZE_USD,
            }
            entries += 1
    return entries, exits


def _evolve(state: dict[str, Any]) -> None:
    population = state["population"]
    ranked = sorted(population, key=lambda s: _rank_key(_metrics(s)), reverse=True)
    elite_count = max(2, int(round(len(ranked) * ELITE_FRACTION)))
    elites = ranked[:elite_count]
    retired = ranked[elite_count:]
    archive = _load_json(ARCHIVE_PATH, [])
    if not isinstance(archive, list):
        archive = []
    retired_at = _now()
    for item in retired:
        archive.append({**_metrics(item), "retired_at": retired_at, "retired_reason": "evolution_replacement"})
    _atomic_json(ARCHIVE_PATH, archive)
    generation = int(state["generation"]) + 1
    seed = int(hashlib.sha256(f"{generation}:{state['total_cycles']}".encode()).hexdigest()[:16], 16)
    rng = random.Random(seed)
    next_population = []
    for index, elite in enumerate(elites):
        survivor = deepcopy(elite)
        survivor["generation"] = generation
        survivor["status"] = "ELITE"
        next_population.append(survivor)
    while len(next_population) < POPULATION:
        a = rng.choice(elites)
        b = rng.choice(elites)
        parameters = _recombine(a["parameters"], b["parameters"], rng)
        next_population.append(_new_strategy(generation, len(next_population), parameters))
    state["population"] = next_population[:POPULATION]
    state["generation"] = generation
    state["closed_since_evolution"] = 0
    state["last_evolution_at"] = _now()


def run_cycle(scanner_path: Path = SCANNER_STATE_PATH, state_path: Path = STATE_PATH, leaderboard_path: Path = LEADERBOARD_PATH) -> dict[str, Any]:
    with _lock:
        state = _load_json(state_path, None)
        if not isinstance(state, dict) or state.get("version") != VERSION or not isinstance(state.get("population"), list):
            state = _default_state()
        tokens = _market_tokens(scanner_path)
        entries = exits = 0
        for strategy in state["population"]:
            a, b = _step_strategy(strategy, tokens)
            entries += a
            exits += b
        state["total_cycles"] = int(state.get("total_cycles", 0)) + 1
        state["total_shadow_entries"] = int(state.get("total_shadow_entries", 0)) + entries
        state["total_shadow_exits"] = int(state.get("total_shadow_exits", 0)) + exits
        state["closed_since_evolution"] = int(state.get("closed_since_evolution", 0)) + exits
        if state["closed_since_evolution"] >= EVOLVE_EVERY_CLOSED:
            _evolve(state)
        state["last_cycle_at"] = _now()
        state["updated_at"] = state["last_cycle_at"]
        state["last_error"] = None
        board = _leaderboard(state)
        _atomic_json(state_path, state)
        _atomic_json(leaderboard_path, {
            "version": VERSION,
            "updated_at": state["updated_at"],
            "generation": state["generation"],
            "population": len(state["population"]),
            "minimum_trades_to_promote": MIN_TRADES_TO_RANK,
            "top5": board,
            "automatic_production_promotion_allowed": False,
            "simulation_only": True,
        })
        return status(state_path, leaderboard_path)


def status(state_path: Path = STATE_PATH, leaderboard_path: Path = LEADERBOARD_PATH) -> dict[str, Any]:
    state = _load_json(state_path, {})
    board = _load_json(leaderboard_path, {})
    return {
        **contract(),
        "ready": True,
        "interval_seconds": INTERVAL,
        "generation": state.get("generation", 0),
        "total_cycles": state.get("total_cycles", 0),
        "total_shadow_entries": state.get("total_shadow_entries", 0),
        "total_shadow_exits": state.get("total_shadow_exits", 0),
        "last_cycle_at": state.get("last_cycle_at"),
        "last_evolution_at": state.get("last_evolution_at"),
        "last_error": state.get("last_error"),
        "archived_strategies": len(_load_json(ARCHIVE_PATH, [])),
        "top5": board.get("top5", []),
        "minimum_trades_to_promote": MIN_TRADES_TO_RANK,
    }


def open_research_addresses(state_path: Path = STATE_PATH) -> set[str]:
    state = _load_json(state_path, {})
    addresses: set[str] = set()
    for strategy in state.get("population", []) if isinstance(state, dict) else []:
        positions = strategy.get("open_positions", {}) if isinstance(strategy, dict) else {}
        if isinstance(positions, dict):
            addresses.update(str(x) for x in positions if x)
    return addresses


def _next_champion_version(current: str) -> str:
    text = str(current or "strategy_0")
    head, sep, tail = text.rpartition("_")
    if sep and tail.isdigit():
        return f"{head}_{int(tail) + 1}"
    return f"{text}_phase23"


def _append_promotion_history(record: dict[str, Any], path: Path = PROMOTION_HISTORY_PATH) -> None:
    history = _load_json(path, [])
    if not isinstance(history, list):
        history = []
    previous_hash = history[-1].get("record_hash", "0" * 64) if history else "0" * 64
    payload = {**record, "previous_record_hash": previous_hash}
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    payload["record_hash"] = hashlib.sha256(encoded).hexdigest()
    history.append(payload)
    _atomic_json(path, history)


def promote_top5_strategy(strategy_id: str, confirmation: str) -> dict[str, Any]:
    """Manually promote one currently eligible Top-5 research strategy.

    This deliberately reuses the frozen Phase 5 manual request + atomic
    transaction path so stale-Champion protection, recovery, rollback snapshot,
    immutable promotion audit, idempotency, and safety flags remain authoritative.
    """
    if confirmation != "PROMOTE":
        raise ValueError("Explicit PROMOTE confirmation is required.")
    with _lock:
        state = _load_json(STATE_PATH, {})
        board = _leaderboard(state) if isinstance(state.get("population"), list) else []
        selected = next((x for x in board if x["strategy_id"] == strategy_id), None)
        if selected is None:
            raise ValueError("Strategy is not currently in the Top 5.")
        if not selected.get("promotion_eligible"):
            raise ValueError(
                "Strategy is not confidence-backed for promotion yet. "
                f"Requires >= {MIN_TRADES_TO_RANK} trades, Wilson 95% floor >= "
                f"{MIN_WILSON_TO_PROMOTE:.1f}%, positive expectancy, and PF > 1."
            )

        parameters = validate_strategy_parameters(selected["parameters"], require_all=True)
        current = load_champion_config(CHAMPION_PATH)
        if not isinstance(current, dict):
            raise ValueError("Canonical Champion is unavailable.")

        current_version = current["champion_version"]
        test_id = f"phase23_research_{strategy_id}"
        proposal_id = f"phase23_proposal_{strategy_id}"
        current_parameters = deepcopy(current["parameters"])
        proposed_changes = {
            key: value
            for key, value in parameters.items()
            if current_parameters.get(key) != value
        }
        if not proposed_changes:
            raise ValueError("Selected strategy already matches the current bot Champion.")

        experiment = {
            "test_id": test_id,
            "proposal_id": proposal_id,
            "status": "DECIDED",
            "decision": "ACCEPTED",
            "promotion_status": "PENDING_MANUAL_PROMOTION",
            "champion_version": current_version,
            "challenger_version": strategy_id,
            "champion_parameters": current_parameters,
            "challenger_parameters": deepcopy(parameters),
            "automatic_promotion_allowed": False,
            "experiment_can_mutate_champion": False,
            "real_money_execution_allowed": False,
        }
        proposal = {
            "proposal_id": proposal_id,
            "test_id": test_id,
            "status": "ACCEPTED_PENDING_PROMOTION",
            "champion_version": current_version,
            "proposed_challenger_version": strategy_id,
            "current_parameters": current_parameters,
            "proposed_parameters": proposed_changes,
            "automatic_promotion_allowed": False,
        }

        request_result = evaluate_promotion_request(
            experiment_result=experiment,
            proposal=proposal,
            champion_config=current,
            requested_test_id=test_id,
            requested_proposal_id=proposal_id,
            manual_approval=True,
        )
        if request_result.get("request_ready") is not True:
            raise ValueError("Protected Phase 5 manual promotion gate did not authorize this request.")
        request = request_result.get("promotion_request")
        if not isinstance(request, dict):
            raise ValueError("Protected Phase 5 promotion request was not created.")

        transaction = execute_atomic_champion_promotion(
            experiment_result=experiment,
            proposal=proposal,
            promotion_request=request,
            champion_path=CHAMPION_PATH,
        )
        promoted = transaction.get("new_champion")
        if not isinstance(promoted, dict):
            raise ValueError("Protected promotion transaction did not return the new Champion.")

        record = {
            "event": "PHASE23_MANUAL_TOP5_PROMOTION",
            "promoted_at": _now(),
            "strategy_id": strategy_id,
            "rank_at_promotion": selected["rank"],
            "research_metrics": selected,
            "previous_champion_version": current_version,
            "new_champion_version": promoted["champion_version"],
            "new_parameters_fingerprint": promoted["parameters_fingerprint"],
            "phase5_request_id": transaction.get("request_id"),
            "phase5_transaction_status": transaction.get("status"),
            "phase5_audit_recorded": transaction.get("audit_recorded"),
            "manual_user_action": True,
            "automatic_promotion": False,
            "simulation_only": True,
        }
        _append_promotion_history(record)
        return {
            "ok": True,
            "message": "Research strategy promoted through the protected Phase 5 transaction.",
            "strategy_id": strategy_id,
            "previous_champion_version": current_version,
            "new_champion_version": promoted["champion_version"],
            "parameters": promoted["parameters"],
            "rollback_snapshot_created": True,
            "promotion_audit_recorded": transaction.get("audit_recorded", False),
            "research_continues": True,
            "takes_effect_next_scanner_cycle": True,
            "automatic_promotion": False,
            "real_money_execution": False,
        }


def _worker() -> None:
    while True:
        try:
            run_cycle()
        except Exception as exc:
            try:
                state = _load_json(STATE_PATH, _default_state())
                state["last_error"] = f"{type(exc).__name__}: {exc}"
                state["updated_at"] = _now()
                _atomic_json(STATE_PATH, state)
            except Exception:
                pass
        time.sleep(INTERVAL)


def start_worker() -> bool:
    global _started
    with _lock:
        if _started:
            return False
        thread = threading.Thread(target=_worker, name="phase23-evolution", daemon=True)
        thread.start()
        _started = True
        return True