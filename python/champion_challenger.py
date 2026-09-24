"""Champion vs. Challenger strategy testing for simulation only."""

import json
from pathlib import Path

from datetime import datetime, timezone

from python.strategy import calculate_score

HISTORY_PATH = Path(__file__).with_name("champion_challenger_history.json")

SHADOW_HISTORY_PATH = Path(__file__).with_name("champion_challenger_shadow_history.json")

CHAMPION_VERSION = "strategy_14"
CHALLENGER_VERSION = "challenger_1"
MIN_OBSERVATIONS = 100


def get_strategy_versions():
    return {
        "champion": CHAMPION_VERSION,
        "challenger": CHALLENGER_VERSION,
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

def load_comparison_history():
    with open(HISTORY_PATH, "r") as file:
        return json.load(file)

def save_comparison_observation(observation):
    history = load_comparison_history()
    history.append(observation)

    with open(HISTORY_PATH, "w") as file:
        json.dump(history, file, indent=2)

def summarize_comparison_history():
    history = load_comparison_history()

    validation = [
        item for item in history
        if item.get("dataset") == "validation"
]

    if not history:
        return {
            "observations": 0,
            "agreements": 0,
            "differences": 0,
            "champion_passes": 0,
            "challenger_passes": 0,
        }

    agreements = sum(
        item["champion_score"] == item["challenger_score"]
        for item in validation    )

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
        item for item in history
        if item.get("dataset") == "validation"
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
        "entry_price": entry_price,
        "position_size_usd": position_size_usd,
        "take_profit_pct": take_profit_pct,
        "stop_loss_pct": stop_loss_pct,
        "opened_at": datetime.now(timezone.utc).isoformat(),
        "status": "open",
    }

def load_shadow_history():
    with open(SHADOW_HISTORY_PATH, "r") as file:
        return json.load(file)

def save_shadow_result(result):
    history = load_shadow_history()
    history.append(result)

    with open(SHADOW_HISTORY_PATH, "w") as file:
        json.dump(history, file, indent=2)

def calculate_shadow_exit_prices(result):
    entry_price = result["entry_price"]

    take_profit_price = entry_price * (
        1 + result["take_profit_pct"]
    )

    stop_loss_price = entry_price * (
        1 - result["stop_loss_pct"]
    )

    return take_profit_price, stop_loss_price

def check_shadow_exit(result, current_price):
    take_profit_price, stop_loss_price = calculate_shadow_exit_prices(result)

    if current_price >= take_profit_price:
        return "take_profit"

    if current_price <= stop_loss_price:
        return "stop_loss"

    return "open"

def calculate_shadow_pnl(result, exit_price):
    entry_price = result["entry_price"]
    position_size = result["position_size_usd"]

    return_pct = (exit_price - entry_price) / entry_price
    return round(position_size * return_pct, 2)

def close_shadow_result(result, exit_price, exit_reason):
    result["exit_price"] = exit_price
    result["exit_reason"] = exit_reason
    result["pnl_usd"] = calculate_shadow_pnl(result, exit_price)
    result["closed_at"] = datetime.now(timezone.utc).isoformat()
    result["status"] = "closed"

    return result