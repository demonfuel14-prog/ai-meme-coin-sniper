from typing import Any
import json
from pathlib import Path
from statistics import median
from python.storage_paths import data_path

HISTORY_FILE = data_path(
    "paper_trade_history.json"
)

def analyze_trade_history(
    closed_trades: list[dict[str, Any]],
) -> dict[str, Any]:
    """Analyze completed simulated trades."""

    total_trades = len(closed_trades)

    if total_trades == 0:
        return {
            "total_trades": 0,
            "wins": 0,
            "losses": 0,
            "win_rate": 0.0,
        }

    wins = [
        trade
        for trade in closed_trades
        if float(trade.get("realized_pnl_usd", 0)) > 0
    ]

    losses = [
        trade
        for trade in closed_trades
        if float(trade.get("realized_pnl_usd", 0)) < 0
    ]

    win_rate = (len(wins) / total_trades) * 100

    return {
        "total_trades": total_trades,
        "wins": len(wins),
        "losses": len(losses),
        "win_rate": win_rate,
    }

def calculate_performance(
    closed_trades: list[dict[str, Any]],
) -> dict[str, float]:
    """Calculate performance metrics from simulated trades."""

    profits = [
        float(trade.get("realized_pnl_usd", 0))
        for trade in closed_trades
    ]

    wins = [pnl for pnl in profits if pnl > 0]
    losses = [pnl for pnl in profits if pnl < 0]

    average_win = (
        sum(wins) / len(wins)
        if wins
        else 0.0
    )

    average_loss = (
        sum(losses) / len(losses)
        if losses
        else 0.0
    )

    gross_profit = sum(wins)
    gross_loss = abs(sum(losses))

    profit_factor = (
        gross_profit / gross_loss
        if gross_loss > 0
        else 0.0
    )

    return {
        "average_win": average_win,
        "average_loss": average_loss,
        "profit_factor": profit_factor,
    }

def _average(trades: list[dict[str, Any]], field: str) -> float:
    """Return the average value of an entry field."""
    if not trades:
        return 0.0

    values = [
        float(trade.get(field, 0) or 0)
        for trade in trades
    ]

    return sum(values) / len(values)

def _median(trades: list[dict[str, Any]], field: str) -> float:
    """Return the median value of an entry field."""
    if not trades:
        return 0.0

    values = [
        float(trade.get(field, 0) or 0)
        for trade in trades
    ]

    return float(median(values))

def compare_entry_conditions(
    closed_trades: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compare entry conditions for winning and losing trades."""

    winners = [
        trade
        for trade in closed_trades
        if float(trade.get("realized_pnl_usd", 0)) > 0
    ]

    losers = [
        trade
        for trade in closed_trades
        if float(trade.get("realized_pnl_usd", 0)) < 0
    ]

    return {
        "winner_avg_liquidity": _average(
            winners, "liquidity_at_entry"
        ),
        "loser_avg_liquidity": _average(
            losers, "liquidity_at_entry"
        ),
                "winner_avg_volume": _average(
            winners, "volume_at_entry"
        ),
        "loser_avg_volume": _average(
            losers, "volume_at_entry"
        ),
                "winner_avg_buys": _average(
            winners, "buys_at_entry"
        ),
        "loser_avg_buys": _average(
            losers, "buys_at_entry"
        ),
                "winner_avg_sells": _average(
            winners, "sells_at_entry"
        ),
        "loser_avg_sells": _average(
            losers, "sells_at_entry"
        ),
                "winner_avg_transactions": _average(
            winners, "transactions_at_entry"
        ),
        "loser_avg_transactions": _average(
            losers, "transactions_at_entry"
        ),
                "winner_avg_score": _average(
            winners, "score_at_entry"
        ),
        "loser_avg_score": _average(
            losers, "score_at_entry"
        ),
                "winner_avg_buy_sell_ratio": _average_buy_sell_ratio(
            winners
        ),
        "loser_avg_buy_sell_ratio": _average_buy_sell_ratio(
            losers
        ),
                "winner_median_liquidity": _median(
            winners, "liquidity_at_entry"
        ),
        "loser_median_liquidity": _median(
            losers, "liquidity_at_entry"
        ),
        "winner_median_volume": _median(
            winners, "volume_at_entry"
        ),
        "loser_median_volume": _median(
            losers, "volume_at_entry"
        ),
        "winner_median_transactions": _median(
            winners, "transactions_at_entry"
        ),
        "loser_median_transactions": _median(
            losers, "transactions_at_entry"
        ),
        "winner_median_score": _median(
            winners, "score_at_entry"
        ),
        "loser_median_score": _median(
            losers, "score_at_entry"
        ),
        "winner_median_buys": _median(
            winners, "buys_at_entry"
        ),
        "loser_median_buys": _median(
            losers, "buys_at_entry"
        ),
                "winner_median_sells": _median(
            winners, "sells_at_entry"
        ),
        "loser_median_sells": _median(
            losers, "sells_at_entry"
        ),
                "winner_median_buy_sell_ratio": _median_buy_sell_ratio(
            winners
        ),
        "loser_median_buy_sell_ratio": _median_buy_sell_ratio(
            losers
        ),
    }

def _buy_sell_ratio(trade: dict[str, Any]) -> float:
    """Return the buy-to-sell ratio at entry."""
    buys = float(trade.get("buys_at_entry", 0) or 0)
    sells = float(trade.get("sells_at_entry", 0) or 0)

    if sells <= 0:
        return 0.0

    return buys / sells

def _average_buy_sell_ratio(
    trades: list[dict[str, Any]],
) -> float:
    """Return the average buy-to-sell ratio."""
    if not trades:
        return 0.0

    ratios = [
        _buy_sell_ratio(trade)
        for trade in trades
    ]

    return sum(ratios) / len(ratios)

def _median_buy_sell_ratio(
    trades: list[dict[str, Any]],
) -> float:
    """Return the median buy-to-sell ratio."""
    if not trades:
        return 0.0

    ratios = [
        _buy_sell_ratio(trade)
        for trade in trades
    ]

    return float(median(ratios))

def _win_rate(trades: list[dict[str, Any]]) -> float:
    """Return the win rate for a group of completed trades."""
    if not trades:
        return 0.0

    wins = sum(
        1
        for trade in trades
        if float(trade.get("realized_pnl_usd", 0) or 0) > 0
    )

    return (wins / len(trades)) * 100

def analyze_volume_buckets(
    closed_trades: list[dict[str, Any]],
) -> dict[str, Any]:
    """Analyze win rates across entry-volume ranges."""

    buckets = {
    "under_100k": [],
    "100k_to_250k": [],
    "250k_to_500k": [],
    "500k_to_1m": [],
    "over_1m": [],
}

    for trade in closed_trades:
        volume = float(trade.get("volume_at_entry", 0) or 0)

        if volume < 100_000:
            buckets["under_100k"].append(trade)
        elif volume < 250_000:
            buckets["100k_to_250k"].append(trade)
        elif volume < 500_000:
            buckets["250k_to_500k"].append(trade)
        elif volume < 1_000_000:
            buckets["500k_to_1m"].append(trade)
        else:
            buckets["over_1m"].append(trade)

    results = {}

    for name, trades in buckets.items():
        results[name] = {
    "trades": len(trades),
    "win_rate": _win_rate(trades),
}

    return results

def analyze_liquidity_buckets(
    closed_trades: list[dict[str, Any]],
) -> dict[str, Any]:
    """Analyze win rates across entry-liquidity ranges."""

    buckets = {
    "under_15k": [],
    "15k_to_25k": [],
    "25k_to_40k": [],
    "40k_to_60k": [],
    "over_60k": [],
}

    for trade in closed_trades:
        liquidity = float(trade.get("liquidity_at_entry", 0) or 0)

        if liquidity < 15_000:
            buckets["under_15k"].append(trade)
        elif liquidity < 25_000:
            buckets["15k_to_25k"].append(trade)
        elif liquidity < 40_000:
            buckets["25k_to_40k"].append(trade)
        elif liquidity < 60_000:
            buckets["40k_to_60k"].append(trade)
        else:
            buckets["over_60k"].append(trade)

    results = {}

    for name, trades in buckets.items():
        results[name] = {
"trades": len(trades),
"win_rate": _win_rate(trades),
}

    return results

def analyze_buy_sell_ratio_buckets(
    closed_trades: list[dict[str, Any]],
) -> dict[str, Any]:
    """Analyze win rates across entry buy-to-sell ratio ranges."""

    buckets = {
        "1.10_to_1.20": [],
        "1.20_to_1.30": [],
        "1.30_to_1.40": [],
        "1.40_to_1.60": [],
        "over_1.60": [],
    }

    for trade in closed_trades:
        ratio = _buy_sell_ratio(trade)

        if ratio < 1.20:
            buckets["1.10_to_1.20"].append(trade)
        elif ratio < 1.30:
            buckets["1.20_to_1.30"].append(trade)
        elif ratio < 1.40:
            buckets["1.30_to_1.40"].append(trade)
        elif ratio < 1.60:
            buckets["1.40_to_1.60"].append(trade)
        else:
            buckets["over_1.60"].append(trade)

    results = {}

    for name, trades in buckets.items():
        results[name] = {
            "trades": len(trades),
            "win_rate": _win_rate(trades),
        }

    return results

def analyze_transaction_buckets(
    closed_trades: list[dict[str, Any]],
) -> dict[str, Any]:
    """Analyze win rates across entry transaction-count ranges."""

    buckets = {
        "under_2k": [],
        "2k_to_5k": [],
        "5k_to_10k": [],
        "10k_to_20k": [],
        "over_20k": [],
    }

    for trade in closed_trades:
        transactions = float(trade.get("transactions_at_entry", 0) or 0)
        if transactions < 2_000:
            buckets["under_2k"].append(trade)
        elif transactions < 5_000:
            buckets["2k_to_5k"].append(trade)
        elif transactions < 10_000:
            buckets["5k_to_10k"].append(trade)
        elif transactions < 20_000:
            buckets["10k_to_20k"].append(trade)
        else:
            buckets["over_20k"].append(trade)

    results = {}

    for name, trades in buckets.items():
        results[name] = {
            "trades": len(trades),
            "win_rate": _win_rate(trades),
    }

    return results

def analyze_score_buckets(
    closed_trades: list[dict[str, Any]],
) -> dict[str, Any]:
    """Analyze win rates across entry score ranges."""

    buckets = {
        "under_55": [],
        "55_to_60": [],
        "60_to_65": [],
        "65_to_70": [],
        "over_70": [],
    }

    for trade in closed_trades:
        score = float(trade.get("score_at_entry", 0) or 0)

        if score < 55:
            buckets["under_55"].append(trade)
        elif score < 60:
            buckets["55_to_60"].append(trade)
        elif score < 65:
            buckets["60_to_65"].append(trade)
        elif score < 70:
            buckets["65_to_70"].append(trade)
        else:
            buckets["over_70"].append(trade)

    results = {}

    for name, trades in buckets.items():
        results[name] = {
            "trades": len(trades),
            "win_rate": _win_rate(trades),
        }

    return results

def analyze_profit_loss(closed_trades: list[dict[str, Any]]) -> dict[str, Any]:
    """Analyze profit and loss across completed simulated trades."""

    if not closed_trades:
        return {
            "total_pnl": 0.0,
            "average_pnl": 0.0,
            "average_win": 0.0,
            "average_loss": 0.0,
            "win_rate": 0.0,
            "profit_factor": 0.0,
        }

    pnls = [
        float(trade.get("realized_pnl_usd", 0) or 0)
        for trade in closed_trades
    ]

    wins = [pnl for pnl in pnls if pnl > 0]
    losses = [pnl for pnl in pnls if pnl < 0]

    total_pnl = sum(pnls)
    average_pnl = total_pnl / len(pnls)
    average_win = sum(wins) / len(wins) if wins else 0.0
    average_loss = sum(losses) / len(losses) if losses else 0.0

    gross_profit = sum(wins)
    gross_loss = abs(sum(losses))
    profit_factor = (
        gross_profit / gross_loss
        if gross_loss > 0
        else 0.0
    )

    win_rate = (len(wins) / len(pnls)) * 100

    return {
        "total_pnl": total_pnl,
        "average_pnl": average_pnl,
        "average_win": average_win,
        "average_loss": average_loss,
        "win_rate": win_rate,
        "profit_factor": profit_factor,
    }
        
def generate_learning_report(
    closed_trades: list[dict[str, Any]],
) -> dict[str, Any]:
    """Generate observations from completed simulated trades."""

    comparison = compare_entry_conditions(closed_trades)
    volume_buckets = analyze_volume_buckets(closed_trades)
    liquidity_buckets = analyze_liquidity_buckets(closed_trades)
    buy_sell_ratio_buckets = analyze_buy_sell_ratio_buckets(closed_trades)
    transaction_buckets = analyze_transaction_buckets(closed_trades)
    score_buckets = analyze_score_buckets(closed_trades)
    profit_loss = analyze_profit_loss(closed_trades)

    return {
        "trades_analyzed": len(closed_trades),
        "entry_comparison": comparison,
        "volume_buckets": volume_buckets,
        "liquidity_buckets": liquidity_buckets,
        "buy_sell_ratio_buckets": buy_sell_ratio_buckets,
        "transaction_buckets": transaction_buckets,
        "score_buckets": score_buckets,
        "profit_loss": profit_loss,
    }

def load_trade_history() -> dict[str, Any]:
    """Load the saved paper-trading history."""
    if not HISTORY_FILE.exists():
        return {}

    with HISTORY_FILE.open("r", encoding="utf-8") as file:
        return json.load(file)

def analyze_saved_history() -> dict[str, Any]:
    """Analyze the closed trades stored in paper-trade history."""
    history = load_trade_history()
    closed_trades = history.get("closed_trades", [])

    return generate_learning_report(closed_trades)

if __name__ == "__main__":
    report = analyze_saved_history()
    print(json.dumps(report, indent=2))