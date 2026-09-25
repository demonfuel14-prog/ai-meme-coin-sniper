import argparse
import json
import os
from pathlib import Path
from datetime import datetime, timezone
from python.champion_challenger import (
    get_strategy_versions,
    build_comparison,
    calculate_challenger_score,
    save_comparison_observation,
    create_shadow_result,
    load_shadow_history,
    save_shadow_result,
    check_shadow_exit,
    close_shadow_result,
    save_shadow_history,
    get_validation_run_id,
    validation_run_is_full,
    validate_validation_run_id,
)


import requests

try:
    from python.paper_trading import PaperTrader, PaperTradingError
    from python.strategy import calculate_score
except ModuleNotFoundError:
    from paper_trading import PaperTrader, PaperTradingError
    from strategy import calculate_score


# ---------------- SETTINGS ----------------

MAX_TOKENS = 10
MAX_CANDIDATES = 30
SCORE_THRESHOLD = 65

STARTING_BALANCE = 1_000.0
SIMULATED_POSITION_SIZE_USD = 100.0

DATASET = os.getenv("DATASET", "development")

if DATASET not in ("development", "validation"):
    raise ValueError(
        "DATASET must be either 'development' or 'validation'."
    )

if DATASET == "validation":
    validate_validation_run_id()

DEFAULT_STOP_LOSS_PCT = 7.5
DEFAULT_TAKE_PROFIT_PCT = 20.0

PAPER_HISTORY_PATH = Path(__file__).with_name("paper_trade_history.json")
SCANNER_STATE_PATH = Path(__file__).with_name("scanner_state.json")

PROFILE_URL = "https://api.dexscreener.com/token-profiles/latest/v1"


def get_settings():
    parser = argparse.ArgumentParser(
        description="Live Solana scanner with simulation-only paper trading."
    )

    parser.add_argument(
        "--stop-loss",
        type=float,
        default=DEFAULT_STOP_LOSS_PCT,
    )

    parser.add_argument(
        "--take-profit",
        type=float,
        default=DEFAULT_TAKE_PROFIT_PCT,
    )

    return parser.parse_args()


def print_portfolio_summary(paper_trader):
    summary = paper_trader.summary()

    portfolio_value = (
        summary["virtual_balance"]
        + summary["open_value"]
    )

    print()
    print("========================================")
    print("📊 PAPER-TRADING PORTFOLIO")
    print("Simulation only - no wallet or real trades")
    print("========================================")

    print(
        "Starting Balance:   $",
        f"{summary['starting_balance']:,.2f}",
    )

    print(
        "Virtual Balance:    $",
        f"{summary['virtual_balance']:,.2f}",
    )

    print(
        "Open Position Value:$",
        f"{summary['open_value']:,.2f}",
    )

    print(
        "Portfolio Value:    $",
        f"{portfolio_value:,.2f}",
    )

    print(
        "Unrealized P/L:     $",
        f"{summary['unrealized_pnl']:+,.2f}",
    )

    print(
        "Realized P/L:       $",
        f"{summary['realized_pnl']:+,.2f}",
    )

    print(
        "Total P/L:          $",
        f"{summary['total_pnl']:+,.2f}",
    )

    print("Closed Trades:", len(summary["closed_trades"]))
    print("Win Rate:", f"{summary['win_rate']:.2f}%")
    print("Stop-Loss:", f"{summary['stop_loss_pct']:.2f}%")
    print("Take-Profit:", f"{summary['take_profit_pct']:.2f}%")

    if summary["open_positions"]:
        print()
        print("OPEN POSITIONS")
        print("--------------")

        for position in summary["open_positions"]:
            print("----------------------------------------")
            print("🪙", position["name"])
            print("Symbol:", position["symbol"])
            print("Address:", position["address"])

            print(
                "Entry Price:   $",
                f"{position['entry_price']:.10f}",
            )

            print(
                "Current Price: $",
                f"{position['current_price']:.10f}",
            )

            print(
                "Position Value:$",
                f"{position['current_value_usd']:,.2f}",
            )

            print(
                "Position P/L:  $",
                f"{position['pnl_usd']:+,.2f}",
            )

            print(
                "Position P/L:",
                f"{position['pnl_pct']:+.2f}%",
            )


def save_scanner_state(tokens, tokens_scanned, errors):
    state = {
        "last_scan_at": datetime.now(timezone.utc).isoformat(),
        "tokens": tokens,
        "tokens_scanned": tokens_scanned,
        "tokens_passing": sum(
            1 for token in tokens if token.get("passed")
        ),
        "errors": errors,
        "data_source": "DEX Screener public API",
    }

    temporary_path = SCANNER_STATE_PATH.with_suffix(".tmp")

    try:
        temporary_path.write_text(
            json.dumps(state, indent=2) + "\n",
            encoding="utf-8",
        )

        os.replace(
            temporary_path,
            SCANNER_STATE_PATH,
        )

    except OSError as error:
        print("⚠️ Could not save scanner state:")
        print(error)


settings = get_settings()
strategy_versions = get_strategy_versions()


print("🚀 AI MEME COIN SNIPER")
print("======================")
print("Simulation only - no wallet or real trades")


# ---------------- PAPER TRADER ----------------

try:
    paper_trader = PaperTrader(
        history_path=PAPER_HISTORY_PATH,
        starting_balance=STARTING_BALANCE,
        position_size_usd=SIMULATED_POSITION_SIZE_USD,
        stop_loss_pct=settings.stop_loss,
        take_profit_pct=settings.take_profit,
        strategy_version=strategy_versions["champion"],
    )

except PaperTradingError as error:
    paper_trader = None

    print("❌ Paper trading unavailable:")
    print(error)


analyzed_tokens = []
dashboard_tokens = []
scan_errors = []


# ---------------- GET TOKEN PROFILES ----------------

try:
    response = requests.get(
        PROFILE_URL,
        timeout=10,
    )

    response.raise_for_status()

    profiles = response.json()

except Exception as error:
    print("❌ Error getting token profiles:")
    print(error)
    raise SystemExit(1)


# ---------------- SOLANA TOKENS ----------------

solana_tokens = []

for profile in profiles:

    if profile.get("chainId") != "solana":
        continue

    token_address = profile.get("tokenAddress")

    if not token_address:
        continue

    if token_address in solana_tokens:
        continue

    solana_tokens.append(token_address)

    if len(solana_tokens) >= MAX_CANDIDATES:
        break


print()
print(
    "🔎 Found",
    len(solana_tokens),
    "recent Solana tokens",
)
print()

candidate_scan_addresses = set(solana_tokens)

if paper_trader is not None:
    for position in paper_trader.state.get("open_positions", []):
        address = position.get("address")
        if address and address not in solana_tokens:
            solana_tokens.append(address)

# ---------------- ANALYZE ----------------

for token_address in solana_tokens:

    dashboard_token = {
        "address": token_address,
        "name": "Unknown",
        "symbol": "Unknown",
        "price": None,
        "liquidityUsd": None,
        "volume24hUsd": None,
        "buys24h": 0,
        "sells24h": 0,
        "transactions24h": 0,
        "score": 0,
        "passed": False,
        "status": "unavailable",
        "pairUrl": None,
    }

    try:

        url = (
            "https://api.dexscreener.com/"
            f"token-pairs/v1/solana/{token_address}"
        )

        response = requests.get(
            url,
            timeout=10,
        )

        if response.status_code != 200:

            dashboard_token["status"] = "api error"
            dashboard_tokens.append(dashboard_token)

            scan_errors.append(
                f"{token_address}: HTTP "
                f"{response.status_code}"
            )

            continue

        pairs = response.json()

        if not pairs:

            dashboard_token["status"] = "no pair data"
            dashboard_tokens.append(dashboard_token)

            scan_errors.append(
                f"{token_address}: no trading pairs"
            )

            continue


        # Find highest-liquidity Solana pair

        valid_pairs = []

        for pair in pairs:

            if pair.get("chainId") != "solana":
                continue

            liquidity_data = pair.get("liquidity") or {}
            liquidity = liquidity_data.get("usd")

            if liquidity is None:
                continue

            try:
                liquidity = float(liquidity)
            except (TypeError, ValueError):
                continue

            valid_pairs.append(
                (liquidity, pair)
            )


        if not valid_pairs:

            dashboard_token["status"] = "no liquidity data"
            dashboard_tokens.append(dashboard_token)

            scan_errors.append(
                f"{token_address}: no usable liquidity"
            )

            continue


        valid_pairs.sort(
            key=lambda item: item[0],
            reverse=True,
        )

        liquidity, pair = valid_pairs[0]


        # Token data

        base_token = pair.get("baseToken") or {}

        name = base_token.get(
            "name",
            "Unknown",
        )

        symbol = base_token.get(
            "symbol",
            "Unknown",
        )

        price = pair.get("priceUsd")

        volume_data = pair.get("volume") or {}
        volume_24h = volume_data.get("h24", 0)

        transaction_data = pair.get("txns") or {}
        txns_24h = transaction_data.get("h24") or {}

        buys = txns_24h.get("buys", 0)
        sells = txns_24h.get("sells", 0)


        try:
            volume_24h = float(volume_24h)
        except (TypeError, ValueError):
            volume_24h = 0.0

        try:
            buys = int(buys)
        except (TypeError, ValueError):
            buys = 0

        try:
            sells = int(sells)
        except (TypeError, ValueError):
            sells = 0


        total_transactions = buys + sells

        score = calculate_score(
            liquidity,
            volume_24h,
            buys,
            sells,
)

        challenger_score = calculate_challenger_score(
            liquidity,
            volume_24h,
            buys,
            sells,
)

        comparison = build_comparison(
            score,
            challenger_score,
)

        if DATASET != "validation" or not validation_run_is_full():
            save_comparison_observation({
                "symbol": symbol,
                "volume_24h_usd": volume_24h,
                "champion_score": score,
                "challenger_score": challenger_score,
                "champion_passed": comparison["champion"]["passed"],
                "challenger_passed": comparison["challenger"]["passed"],
                "dataset": DATASET,
                "validation_run_id": (
                    get_validation_run_id()
                    if DATASET == "validation"
                    else None
                ),
            })

        passed = score >= SCORE_THRESHOLD


        analyzed_tokens.append(
            {
                "name": name,
                "symbol": symbol,
                "address": token_address,
                "price": price,
                "liquidity": liquidity,
                "volume_24h": volume_24h,
                "buys": buys,
                "sells": sells,
                "transactions": total_transactions,
                "score": score,
                "strategy_comparison": comparison,
            }
        )


        dashboard_tokens.append(
            {
                **dashboard_token,
                "name": name,
                "symbol": symbol,
                "price": (
                    None
                    if price is None
                    else str(price)
                ),
                "liquidityUsd": liquidity,
                "volume24hUsd": volume_24h,
                "buys24h": buys,
                "sells24h": sells,
                "transactions24h": total_transactions,
                "score": score,
                "strategy_comparison": comparison,
                "passed": passed,
                "status": (
                    "passing"
                    if passed
                    else "failing"
                ),
                "pairUrl": pair.get("url"),
            }
        )


        # Console display

        print("----------------------------------------")
        print("🪙", name)
        print("Symbol:", symbol)
        print("Address:", token_address)

        print(
            "Price: $",
            price if price is not None else "N/A",
        )

        print(
            "Liquidity: $",
            f"{liquidity:,.2f}",
        )

        print(
            "24h Volume: $",
            f"{volume_24h:,.2f}",
        )

        print("24h Buys:", buys)
        print("24h Sells:", sells)
        print("Transactions:", total_transactions)

        print()
        print(
            "🎯 SCORE:",
            score,
            "/ 80",
        )

        if passed:
            print("🟢 PASSES FILTER")
        else:
            print("🔴 FAILS FILTER")

        print("----------------------------------------")


    except Exception as error:

        dashboard_token["status"] = "error"
        dashboard_tokens.append(dashboard_token)

        scan_errors.append(
            f"{token_address}: {error}"
        )

        print()
        print("⚠️ Error analyzing token:")
        print(token_address)
        print("Error:", error)
        print()


# ---------------- SAVE SCANNER STATE ----------------

new_dashboard_tokens = [
    token
    for token in dashboard_tokens
    if token.get("address") in candidate_scan_addresses
    and token.get("price") is not None
    and token.get("liquidityUsd") is not None
][:MAX_TOKENS]

save_scanner_state(
    new_dashboard_tokens,
    tokens_scanned=len(new_dashboard_tokens),
    errors=scan_errors,
)


print()
print("======================")
print("✅ Scan complete.")
print("======================")

# --------------- CHAMPION VS CHALLENGER SHADOW TRADING ---------------

shadow_history = load_shadow_history()

token_prices = {
    token.get("address"): token.get("price")
    for token in analyzed_tokens
}

shadow_history_changed = False

for result in shadow_history:
    if result.get("status") != "open":
        continue

    current_price = token_prices.get(result.get("token_address"))

    if not current_price:
        continue

    exit_reason = check_shadow_exit(result, current_price)

    if exit_reason == "open":
        continue

    close_shadow_result(
        result,
        exit_price=current_price,
        exit_reason=exit_reason,
    )

    shadow_history_changed = True

if shadow_history_changed:
    save_shadow_history(shadow_history)

open_shadow_positions = [
    result
    for result in shadow_history
    if result.get("status") == "open"
]

open_shadow_keys = {
    (result.get("strategy_version"), result.get("token_address"))
    for result in open_shadow_positions
}

for token in analyzed_tokens:
    token_address = token.get("address")
    symbol = token.get("symbol")
    price = token.get("price")
    comparison = token.get("strategy_comparison")

    if not token_address or not price or not comparison:
        continue

    strategy_roles = [
        ("champion", comparison["champion"]),
        ("challenger", comparison["challenger"]),
    ]

    for role, strategy in strategy_roles:
        if not strategy["passed"]:
            continue

        shadow_key = (strategy["version"], token_address)

        if shadow_key in open_shadow_keys:
            continue

        shadow_result = create_shadow_result(
            strategy_version=strategy["version"],
            role=role,
            symbol=symbol,
            token_address=token_address,
            entry_price=price,
        )

        save_shadow_result(shadow_result)
        open_shadow_keys.add(shadow_key)

# ---------------- PAPER TRADING ----------------

if paper_trader is not None:

    try:

        trade_activity = paper_trader.process_scan(
            analyzed_tokens,
            score_threshold=SCORE_THRESHOLD,
        )

        print()
        print("📋 PAPER-TRADING ACTIVITY")
        print("=========================")

        if trade_activity:

            for activity in trade_activity:
                print(activity)

        else:
            print(
                "No simulated entries or exits this scan."
            )

        print_portfolio_summary(
            paper_trader
        )

    except PaperTradingError as error:

        print()
        print("❌ Paper trading update failed:")
        print(error)