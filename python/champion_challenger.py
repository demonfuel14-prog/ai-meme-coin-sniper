"""Champion vs. Challenger strategy testing for simulation only."""

import json
from pathlib import Path

from python.strategy import calculate_score

HISTORY_PATH = Path(__file__).with_name("champion_challenger_history.json")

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