"""Champion vs. Challenger strategy testing for simulation only."""

CHAMPION_VERSION = "strategy_14"
CHALLENGER_VERSION = "challenger_1"

from python.strategy import calculate_score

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