"""Champion vs. Challenger strategy testing for simulation only."""

import json
import os
from pathlib import Path
import tempfile
from python.storage_paths import data_path
from datetime import datetime, timezone

from python.strategy import calculate_score

HISTORY_PATH = data_path(
    "champion_challenger_history.json"
)

SHADOW_HISTORY_PATH = data_path(
    "champion_challenger_shadow_history.json"
)

CHAMPION_VERSION = "strategy_14"
CHALLENGER_VERSION = "challenger_1"
MIN_OBSERVATIONS = 100
MIN_SHADOW_TRADES = 20
AUTO_PROMOTION_ENABLED = False

VALIDATION_RUN_ID = os.getenv(
    "VALIDATION_RUN_ID",
    "validation_1",
)

def validate_validation_run_id():
    run_id = VALIDATION_RUN_ID.strip()

    if not run_id:
        raise ValueError("VALIDATION_RUN_ID cannot be empty.")

    return run_id

def get_strategy_versions():
    return {
        "champion": CHAMPION_VERSION,
        "challenger": CHALLENGER_VERSION,
    }

def get_validation_run_id():
    return VALIDATION_RUN_ID

def get_validation_observation_count():
    history = load_comparison_history()

    return sum(
        1
        for item in history
        if item.get("dataset") == "validation"
        and item.get("validation_run_id") == VALIDATION_RUN_ID
    )

def validation_run_is_full():
    return get_validation_observation_count() >= MIN_OBSERVATIONS

def get_validation_run_status():
    count = get_validation_observation_count()

    return {
        "validation_run_id": VALIDATION_RUN_ID,
        "observations": count,
        "minimum_observations": MIN_OBSERVATIONS,
        "remaining": max(MIN_OBSERVATIONS - count, 0),
        "full": count >= MIN_OBSERVATIONS,
    }

def evaluate_versions():
    return {
        "champion": CHAMPION_VERSION,
        "challenger": CHALLENGER_VERSION,
    }

def build_comparison(champion_score, challenger_score, score_threshold=65):
    return {
        "champion": {
            "version": CHAMPION_VERSION,
            "score": champion_score,
            "passed": champion_score >= score_threshold,
        },
        "challenger": {
            "version": CHALLENGER_VERSION,
            "score": challenger_score,
            "passed": challenger_score >= score_threshold,
        },
    }

# Challenger strategy logic is intentionally isolated from the Champion.

def calculate_challenger_score(
    liquidity_usd,
    volume_24h_usd,
    buys_24h,
    sells_24h,
):
    if volume_24h_usd >= 500_000:
        return 0

    return calculate_score(
        liquidity_usd,
        volume_24h_usd,
        buys_24h,
        sells_24h,
    )

def _load_json_list(path):
    """Return a JSON list without crashing readers on empty/torn state."""
    path = Path(path)
    if not path.exists():
        return []

    try:
        with path.open("r", encoding="utf-8") as file:
            value = json.load(file)
    except (OSError, json.JSONDecodeError):
        return []

    return value if isinstance(value, list) else []


def _atomic_write_json(path, value):
    """Replace JSON atomically so concurrent dashboard reads never see partial data."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    fd, tmp_name = tempfile.mkstemp(
        prefix=path.name + ".",
        suffix=".tmp",
        dir=str(path.parent),
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(value, file, separators=(",", ":"))
            file.flush()
            os.fsync(file.fileno())
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def load_comparison_history():
    return _load_json_list(HISTORY_PATH)


def save_comparison_observation(observation):
    history = load_comparison_history()
    history.append(observation)
    _atomic_write_json(HISTORY_PATH, history)

def summarize_comparison_history():
    history = load_comparison_history()

    validation = [
        item
        for item in history
        if item.get("dataset") == "validation"
        and item.get("validation_run_id") == VALIDATION_RUN_ID
    ]

    if not validation:
        return {
            "observations": len(history),
            "validation_observations": 0,
            "agreements": 0,
            "differences": 0,
            "champion_passes": 0,
            "challenger_passes": 0,
            "champion_pass_rate": 0.0,
            "challenger_pass_rate": 0.0,
            "minimum_observations": MIN_OBSERVATIONS,
            "ready_for_evaluation": False,
        }

    agreements = sum(
        item["champion_passed"] == item["challenger_passed"]
        for item in validation
    )

    return {
        "observations": len(history),
        "validation_observations": len(validation),
        "agreements": agreements,
        "differences": len(validation) - agreements,
        "champion_passes": sum(
            item["champion_passed"] for item in validation
        ),
       "challenger_passes": sum(
            item["challenger_passed"] for item in validation
        ),
        "champion_pass_rate": sum(
            item["champion_passed"] for item in validation
        ) / len(validation),
        "challenger_pass_rate": sum(
            item["challenger_passed"] for item in validation
        ) / len(validation),
        "minimum_observations": MIN_OBSERVATIONS,
        "ready_for_evaluation": len(validation) >= MIN_OBSERVATIONS,
    }

def has_minimum_observations():
    history = load_comparison_history()

    validation = [
        item
        for item in history
        if item.get("dataset") == "validation"
        and item.get("validation_run_id") == VALIDATION_RUN_ID
    ]

    return len(validation) >= MIN_OBSERVATIONS

def create_shadow_result(
    strategy_version,
    role,
    symbol,
    token_address,
    entry_price,
    position_size_usd=100.0,
    take_profit_pct=0.20,
    stop_loss_pct=0.075,
):
    
    return {
        "strategy_version": strategy_version,
        "role": role,
        "symbol": symbol,
        "token_address": token_address,
        "entry_price": float(entry_price),
        "position_size_usd": position_size_usd,
        "take_profit_pct": take_profit_pct,
        "stop_loss_pct": stop_loss_pct,
        "opened_at": datetime.now(timezone.utc).isoformat(),
        "status": "open",
    }

def load_shadow_history():
    return _load_json_list(SHADOW_HISTORY_PATH)


def save_shadow_result(result):
    history = load_shadow_history()
    history.append(result)
    _atomic_write_json(SHADOW_HISTORY_PATH, history)


def save_shadow_history(history):
    _atomic_write_json(SHADOW_HISTORY_PATH, history)

def calculate_shadow_exit_prices(result):
    entry_price = float(result["entry_price"])

    take_profit_price = entry_price * (
        1 + result["take_profit_pct"]
    )

    stop_loss_price = entry_price * (
        1 - result["stop_loss_pct"]
    )

    return take_profit_price, stop_loss_price

def check_shadow_exit(result, current_price):
    current_price = float(current_price)

    take_profit_price, stop_loss_price = calculate_shadow_exit_prices(result)

    if current_price >= take_profit_price:
        return "take_profit"

    if current_price <= stop_loss_price:
        return "stop_loss"

    return "open"

def calculate_shadow_pnl(result, exit_price):
    entry_price = float(result["entry_price"])
    exit_price = float(exit_price)
    position_size = result["position_size_usd"]

    return_pct = (exit_price - entry_price) / entry_price
    return round(position_size * return_pct, 2)

def close_shadow_result(result, exit_price, exit_reason):
    take_profit_price, stop_loss_price = calculate_shadow_exit_prices(result)

    if exit_reason == "take_profit":
        exit_price = take_profit_price
    elif exit_reason == "stop_loss":
        exit_price = stop_loss_price
    else:
        exit_price = float(exit_price)

    result["exit_price"] = exit_price
    result["exit_reason"] = exit_reason
    result["pnl_usd"] = calculate_shadow_pnl(result, exit_price)
    result["closed_at"] = datetime.now(timezone.utc).isoformat()
    result["status"] = "closed"

    return result

def summarize_shadow_performance():
    history = load_shadow_history()

    closed_results = [
        result
        for result in history
        if result.get("status") == "closed"
    ]

    summary = {}

    for role in ("champion", "challenger"):
        results = [
            result
            for result in closed_results
            if result.get("role") == role
        ]

        wins = [
            result
            for result in results
            if result.get("pnl_usd", 0) > 0
        ]

        losses = [
            result
            for result in results
            if result.get("pnl_usd", 0) < 0
        ]

        total_trades = len(results)

        total_pnl = sum(
            result.get("pnl_usd", 0)
            for result in results
        )

        gross_profit = sum(
            result.get("pnl_usd", 0)
            for result in wins
        )

        gross_loss = abs(sum(
            result.get("pnl_usd", 0)
            for result in losses
        ))

        win_rate = (
            len(wins) / total_trades
            if total_trades > 0
            else 0.0
        )

        average_pnl = (
            total_pnl / total_trades
            if total_trades > 0
            else 0.0
        )

        profit_factor = (
            gross_profit / gross_loss
            if gross_loss > 0
            else None
        )

        summary[role.capitalize()] = {
            "closed_trades": total_trades,
            "wins": len(wins),
            "losses": len(losses),
            "win_rate": round(win_rate, 4),
            "total_pnl_usd": round(total_pnl, 2),
            "average_pnl_usd": round(average_pnl, 2),
            "gross_profit_usd": round(gross_profit, 2),
            "gross_loss_usd": round(gross_loss, 2),
            "profit_factor": (
                round(profit_factor, 2)
                if profit_factor is not None
                else None
            ),
        }

    return summary

def get_shadow_evaluation_status():
    summary = summarize_shadow_performance()
    champion = summary.get("Champion", {})
    challenger = summary.get("Challenger", {})
    champion_trades = champion.get("closed_trades", 0)
    challenger_trades = challenger.get("closed_trades", 0)

    minimum_met = (
        champion_trades >= MIN_SHADOW_TRADES
        and challenger_trades >= MIN_SHADOW_TRADES
    )

    return {
    "minimum_shadow_trades": MIN_SHADOW_TRADES,
    "champion_closed_trades": champion_trades,
    "challenger_closed_trades": challenger_trades,
    "champion_trades_remaining": max(
        MIN_SHADOW_TRADES - champion_trades,
        0,
    ),
    "challenger_trades_remaining": max(
        MIN_SHADOW_TRADES - challenger_trades,
        0,
    ),
    "ready_for_shadow_evaluation": minimum_met,
}

def has_minimum_shadow_trades():
    status = get_shadow_evaluation_status()
    return status["ready_for_shadow_evaluation"]

def compare_shadow_performance():
    summary = summarize_shadow_performance()
    status = get_shadow_evaluation_status()

    champion = summary.get("Champion", {})
    challenger = summary.get("Challenger", {})

    result = {
        "ready": status["ready_for_shadow_evaluation"],
        "status": status,
        "champion": champion,
        "challenger": challenger,
        "challenger_beats_champion": False,
        "reasons": [],
    }

    if not result["ready"]:
        result["reasons"].append(
            "Not enough closed shadow trades."
        )
        return result

    champion_pnl = champion.get("total_pnl_usd", 0)
    challenger_pnl = challenger.get("total_pnl_usd", 0)

    champion_win_rate = champion.get("win_rate", 0)
    challenger_win_rate = challenger.get("win_rate", 0)

    champion_pf = champion.get("profit_factor")
    challenger_pf = challenger.get("profit_factor")

    pnl_better = challenger_pnl > champion_pnl
    win_rate_better = challenger_win_rate > champion_win_rate

    if champion_pf is None:
        profit_factor_better = challenger_pf is not None
    elif challenger_pf is None:
        profit_factor_better = False
    else:
        profit_factor_better = challenger_pf > champion_pf

    improvements = sum([
        pnl_better,
        win_rate_better,
        profit_factor_better,
    ])

    result["challenger_beats_champion"] = improvements >= 2

    if pnl_better:
        result["reasons"].append(
            "Challenger has better total P&L."
        )

    if win_rate_better:
        result["reasons"].append(
            "Challenger has better win rate."
        )

    if profit_factor_better:
        result["reasons"].append(
            "Challenger has better profit factor."
        )

    if not result["challenger_beats_champion"]:
        result["reasons"].append(
            "Challenger did not outperform the Champion "
            "on at least 2 of 3 shadow metrics."
        )

    return result


def get_combined_evaluation_status():
    validation_summary = summarize_comparison_history()
    shadow_comparison = compare_shadow_performance()

    validation_ready = validation_summary.get(
        "ready_for_evaluation",
        False,
    )

    shadow_ready = shadow_comparison.get(
        "ready",
        False,
    )

    return {
        "validation_ready": validation_ready,
        "shadow_ready": shadow_ready,
        "ready_for_final_evaluation": (
            validation_ready and shadow_ready
        ),
        "validation": validation_summary,
        "shadow": shadow_comparison,
    }

def challenger_is_eligible_for_promotion():
    status = get_combined_evaluation_status()

    if not AUTO_PROMOTION_ENABLED:
        return False

    if not status["ready_for_final_evaluation"]:
        return False

    return status["shadow"].get(
        "challenger_beats_champion",
        False,
    )

def get_challenger_evaluation_report():
    status = get_combined_evaluation_status()

    return {
        "champion_version": CHAMPION_VERSION,
        "challenger_version": CHALLENGER_VERSION,
        "auto_promotion_enabled": AUTO_PROMOTION_ENABLED,
        "validation_run_id": VALIDATION_RUN_ID,
        "validation_ready": status["validation_ready"],
        "shadow_ready": status["shadow_ready"],
        "ready_for_final_evaluation": status[
            "ready_for_final_evaluation"
        ],
        "challenger_eligible_for_promotion": (
            challenger_is_eligible_for_promotion()
        ),
        "validation": status["validation"],
        "shadow": status["shadow"],
    }