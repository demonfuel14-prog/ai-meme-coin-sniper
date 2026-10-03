import time
import argparse
import json
import os
from pathlib import Path
from typing import Any
from python.storage_paths import data_path
from python.phase22_counterfactual import record_scan as record_phase22_counterfactual_scan
from python.phase22_winrate_intelligence import (
    attach_features_to_tokens as attach_phase22_features,
    enrich_counterfactual_entries as enrich_phase22_counterfactual_entries,
    maybe_run_research_cycle as maybe_run_phase22_research_cycle,
    observe_pending_counterfactuals as observe_phase22_pending_counterfactuals,
    record_market_snapshots as record_phase22_market_snapshots,
)
from python.champion_runtime import (
    resolve_runtime_champion_config,
)
from datetime import datetime, timezone
from python.learning_history import (
    evaluate_and_record_learning,
)
from python.proposal_evidence import (
    build_proposal_selection_dataset,
)
from python.learning_safeguards import (
    LearningDataSafeguardError,
)
from python.challenger_testing import (
    load_challenger_test_state,
    start_challenger_test,
    get_challenger_paper_history_path,
    validate_execution_model_snapshot,
    get_challenger_test_result_path,
    get_test_champion_paper_history_path,
    record_challenger_observations,
    update_challenger_drain_state,
    finalize_challenger_test_if_ready,
    decide_challenger_test_if_ready,
    recover_decided_experiment_history,
)
from python.experiment_contract import (
    TEST_STATUS_DECIDED,
    TEST_STATUS_DRAINING,
    TEST_STATUS_EVALUATION_READY,
    TEST_STATUS_TESTING,
)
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
from python.phase23_evolution_engine import open_research_addresses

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

PAPER_HISTORY_PATH = data_path(
    "paper_trade_history.json"
)

SCANNER_STATE_PATH = data_path(
    "scanner_state.json"
)

FOUNDRY_RESEARCH_WATCHLIST_PATH = data_path(
    "foundry_research_watchlist.json"
)
FOUNDRY_RESEARCH_WATCHLIST_MAX_ADDRESSES = 12
FOUNDRY_RESEARCH_WATCHLIST_MAX_AGE_SECONDS = 3600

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
            print("🪙", position.get("symbol", "UNKNOWN"))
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


def _load_foundry_research_watchlist():
    try:
        payload = json.loads(
            FOUNDRY_RESEARCH_WATCHLIST_PATH.read_text(encoding="utf-8")
        )
        rows = payload.get("addresses", {}) if isinstance(payload, dict) else {}
        return rows if isinstance(rows, dict) else {}
    except Exception:
        return {}


def _save_foundry_research_watchlist(rows):
    now = datetime.now(timezone.utc)
    retained = []
    for address, seen_at in rows.items():
        try:
            parsed = datetime.fromisoformat(str(seen_at).replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            age = (now - parsed.astimezone(timezone.utc)).total_seconds()
        except Exception:
            continue
        if 0 <= age <= FOUNDRY_RESEARCH_WATCHLIST_MAX_AGE_SECONDS:
            retained.append((parsed, str(address), parsed.isoformat()))
    retained.sort(reverse=True)
    payload = {
        "version": "phase24_foundry_research_watchlist_v1",
        "updated_at": now.isoformat(),
        "addresses": {
            address: seen_at
            for _, address, seen_at in retained[:60]
        },
    }
    temporary = FOUNDRY_RESEARCH_WATCHLIST_PATH.with_name(
        "." + FOUNDRY_RESEARCH_WATCHLIST_PATH.name + ".write"
    )
    try:
        temporary.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        os.replace(temporary, FOUNDRY_RESEARCH_WATCHLIST_PATH)
    finally:
        if temporary.exists():
            try:
                temporary.unlink()
            except OSError:
                pass


settings = get_settings()
strategy_versions = get_strategy_versions()


runtime_champion = (
    resolve_runtime_champion_config(
        legacy_champion_version=(
            strategy_versions["champion"]
        ),
        legacy_parameters={
            "score_threshold": SCORE_THRESHOLD,
            "stop_loss_pct": settings.stop_loss,
            "take_profit_pct": settings.take_profit,
        },
    )
)

runtime_champion_version = runtime_champion[
    "champion_version"
]

runtime_champion_parameters = runtime_champion[
    "parameters"
]

runtime_score_threshold = int(
    runtime_champion_parameters[
        "score_threshold"
    ]
)

runtime_stop_loss_pct = float(
    runtime_champion_parameters[
        "stop_loss_pct"
    ]
)

runtime_take_profit_pct = float(
    runtime_champion_parameters[
        "take_profit_pct"
    ]
)

print()
print(
    "Champion runtime source:",
    runtime_champion["source"],
)
print(
    "Champion runtime version:",
    runtime_champion_version,
)
print(
    "Champion runtime parameters:",
    runtime_champion_parameters,
)


print("🚀 AI MEME COIN SNIPER")
print("======================")
print("Simulation only - no wallet or real trades")


# ---------------- PAPER TRADER ----------------

try:
    paper_trader = PaperTrader(
        history_path=PAPER_HISTORY_PATH,
        starting_balance=STARTING_BALANCE,
        position_size_usd=SIMULATED_POSITION_SIZE_USD,
        stop_loss_pct=runtime_stop_loss_pct,
        take_profit_pct=runtime_take_profit_pct,
        strategy_version=runtime_champion_version,
        enforce_daily_limits=True,
    )

except PaperTradingError as error:
    paper_trader = None

    print("❌ Paper trading unavailable:")
    print(error)

test_champion_trader = None
challenger_trader = None

challenger_test_state = (
    start_challenger_test(
        champion_version=(
            runtime_champion_version
        ),
    )
)

if challenger_test_state is None:
    challenger_test_state = (
        load_challenger_test_state()
    )

if isinstance(challenger_test_state, dict):
    validate_execution_model_snapshot(
        challenger_test_state
    )

if (
    challenger_test_state is not None
    and challenger_test_state.get("status")
    == TEST_STATUS_DECIDED
):
    recover_decided_experiment_history()

if (
    challenger_test_state is not None
    and challenger_test_state.get("status")
        in {
        TEST_STATUS_TESTING,
        TEST_STATUS_DRAINING,
    }
):
    try:
        challenger_test_id = str(
            challenger_test_state["test_id"]
        )

        test_champion_history_path = (
            get_test_champion_paper_history_path(
            challenger_test_id
            )
        )

        test_champion_trader = PaperTrader(
            history_path=(
                test_champion_history_path
            ),
            starting_balance=STARTING_BALANCE,
            position_size_usd=(
                SIMULATED_POSITION_SIZE_USD
            ),
            stop_loss_pct=float(
                challenger_test_state[
                    "champion_parameters"
                ]["stop_loss_pct"]
            ),
            take_profit_pct=float(
                challenger_test_state[
                    "champion_parameters"
                ]["take_profit_pct"]
            ),
            strategy_version=str(
                challenger_test_state[
                    "champion_version"
                ]
            ),
        )

        challenger_version = str(
            challenger_test_state[
                "challenger_version"
            ]
        )

        challenger_history_path = (
            get_challenger_paper_history_path(
                challenger_test_id
            )
        )

        challenger_trader = PaperTrader(
            history_path=challenger_history_path,
            starting_balance=STARTING_BALANCE,
            position_size_usd=(
                SIMULATED_POSITION_SIZE_USD
            ),
            stop_loss_pct=float(
                challenger_test_state[
                    "challenger_parameters"
                ]["stop_loss_pct"]
            ),
            take_profit_pct=float(
                challenger_test_state[
                    "challenger_parameters"
                ]["take_profit_pct"]
            ),
            strategy_version=challenger_version,
        )

    except (
        KeyError,
        TypeError,
        ValueError,
        PaperTradingError,
    ) as error:
        challenger_trader = None

        print(
            "⚠️ Challenger paper trader "
            f"could not start: {error}"
        )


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

# Keep Phase 23 shadow positions priced even after they leave the discovery list.
try:
    candidate_scan_addresses.update(open_research_addresses())
except Exception:
    pass

for active_trader in (
    paper_trader,
    test_champion_trader,
    challenger_trader,
):
    if active_trader is None:
        continue

    for position in active_trader.state.get(
        "open_positions",
        [],
    ):
        address = position.get("address")

        if address and address not in solana_tokens:
            solana_tokens.append(address)

# Keep a small research-only watchlist of recently discovered tokens so
# Foundry receives multiple forward market observations for the SAME token.
# The latest-profile feed churns too quickly to build a two-bar path otherwise.
# These retained addresses are explicitly excluded from production paper,
# challenger, and shadow-trading decisions below.
paper_scan_addresses = set(solana_tokens)
research_watch = _load_foundry_research_watchlist()
research_now = datetime.now(timezone.utc)
for address in candidate_scan_addresses:
    research_watch[str(address)] = research_now.isoformat()

research_candidates = []
for address, seen_at in research_watch.items():
    if address in paper_scan_addresses:
        continue
    try:
        parsed = datetime.fromisoformat(str(seen_at).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        age = (research_now - parsed.astimezone(timezone.utc)).total_seconds()
    except Exception:
        continue
    if 0 <= age <= FOUNDRY_RESEARCH_WATCHLIST_MAX_AGE_SECONDS:
        research_candidates.append((parsed, str(address)))

research_candidates.sort(reverse=True)
research_only_addresses = {
    address
    for _, address in research_candidates[
        :FOUNDRY_RESEARCH_WATCHLIST_MAX_ADDRESSES
    ]
}
for address in sorted(research_only_addresses):
    if address not in solana_tokens:
        solana_tokens.append(address)

_save_foundry_research_watchlist(research_watch)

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

        passed = score >= runtime_score_threshold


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
                "volume_windows": pair.get("volume") or {},
                "transaction_windows": pair.get("txns") or {},
                "price_change": pair.get("priceChange") or {},
                "pair_created_at": pair.get("pairCreatedAt"),
                "fdv": pair.get("fdv"),
                "market_cap": pair.get("marketCap"),
                "boosts_active": (pair.get("boosts") or {}).get("active", 0),
                "website_count": len((pair.get("info") or {}).get("websites") or []),
                "social_count": len((pair.get("info") or {}).get("socials") or []),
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

# Research-watchlist observations feed Phase 22 market snapshots / Foundry
# only. They must never expand the production-paper decision universe.
production_analyzed_tokens = [
    token
    for token in analyzed_tokens
    if token.get("address") not in research_only_addresses
]

# --------------- CHAMPION VS CHALLENGER SHADOW TRADING ---------------

_post_stage_started = time.monotonic()
print("[POSTSCAN TIMING] shadow start", flush=True)

shadow_history = load_shadow_history()

token_prices = {
    token.get("address"): token.get("price")
    for token in production_analyzed_tokens
}

shadow_history_changed = False

for result in shadow_history:
    if result.get("status") != "open":
        continue

    current_price = token_prices.get(
        result.get("token_address")
    )

    if not current_price:
        continue

    exit_reason = check_shadow_exit(
        result,
        current_price,
    )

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
    (
        result.get("strategy_version"),
        result.get("token_address"),
    )
    for result in open_shadow_positions
}

for token in production_analyzed_tokens:
    token_address = token.get("address")
    symbol = token.get("symbol")
    price = token.get("price")
    comparison = token.get(
        "strategy_comparison"
    )

    if (
        not token_address
        or not price
        or not comparison
    ):
        continue

    strategy_roles = [
        (
            "champion",
            comparison["champion"],
        ),
        (
            "challenger",
            comparison["challenger"],
        ),
    ]

    for role, strategy in strategy_roles:
        if not strategy["passed"]:
            continue

        shadow_key = (
            strategy["version"],
            token_address,
        )

        if shadow_key in open_shadow_keys:
            continue

        shadow_result = create_shadow_result(
            strategy_version=strategy["version"],
            role=role,
            symbol=symbol,
            token_address=token_address,
            entry_price=price,
        )

        save_shadow_result(
            shadow_result
        )

        open_shadow_keys.add(
            shadow_key
        )


print(f"[POSTSCAN TIMING] shadow done elapsed={time.monotonic() - _post_stage_started:.2f}s", flush=True)
_post_stage_started = time.monotonic()
print("[POSTSCAN TIMING] phase22_market start", flush=True)

# ---------------- PHASE 22 MARKET INTELLIGENCE ----------------

try:
    phase22_market_snapshot_result = (
        record_phase22_market_snapshots(
            analyzed_tokens
        )
    )
    attach_phase22_features(
        analyzed_tokens
    )
except Exception as error:
    phase22_market_snapshot_result = {
        "simulation_only": True,
        "error": str(error),
    }

print(f"[POSTSCAN TIMING] phase22_market done elapsed={time.monotonic() - _post_stage_started:.2f}s", flush=True)
_post_stage_started = time.monotonic()
print("[POSTSCAN TIMING] phase22_observer start", flush=True)

# Observe existing rejected candidates BEFORE the Step 1
# scanner updater so expired samples are censored first.
try:
    phase22_observer_result = (
        observe_phase22_pending_counterfactuals()
    )
except Exception as error:
    phase22_observer_result = {
        "simulation_only": True,
        "error": str(error),
    }

print(f"[POSTSCAN TIMING] phase22_observer done elapsed={time.monotonic() - _post_stage_started:.2f}s", flush=True)
_post_stage_started = time.monotonic()
print("[POSTSCAN TIMING] phase22_counterfactual start", flush=True)

# ---------------- PHASE 22 COUNTERFACTUAL RESEARCH ----------------

try:
    phase22_counterfactual_result = (
        record_phase22_counterfactual_scan(
            production_analyzed_tokens,
            score_threshold=runtime_score_threshold,
            stop_loss_pct=runtime_stop_loss_pct,
            take_profit_pct=runtime_take_profit_pct,
        )
    )
except Exception as error:
    # Research telemetry must never stop the scanner
    # or alter production-paper trading decisions.
    phase22_counterfactual_result = {
        "simulation_only": True,
        "error": str(error),
    }


print(f"[POSTSCAN TIMING] phase22_counterfactual done elapsed={time.monotonic() - _post_stage_started:.2f}s", flush=True)
_post_stage_started = time.monotonic()
print("[POSTSCAN TIMING] phase22_research_cycle start", flush=True)

# ---------------- PHASE 22 RESEARCH CYCLE ----------------

try:
    from python.phase22_winrate_intelligence import (
        maybe_run_research_cycle
        as maybe_run_phase22_research_cycle,
    )

    phase22_research_cycle_result = (
        maybe_run_phase22_research_cycle()
    )

except Exception as error:

    # Phase 22 is research-only.
    # Failure here must never interrupt paper trading.
    phase22_research_cycle_result = {
        "ran": False,
        "research_only": True,
        "simulation_only": True,
        "error": str(error),
    }


print(f"[POSTSCAN TIMING] phase22_research_cycle done elapsed={time.monotonic() - _post_stage_started:.2f}s", flush=True)
_post_stage_started = time.monotonic()
print("[POSTSCAN TIMING] paper_trading start", flush=True)

# ---------------- PAPER TRADING ----------------

if paper_trader is not None:

    try:

        _paper_step_started = time.monotonic()
        print("[PAPER TIMING] primary_process_scan start", flush=True)  # deploy-trigger
        trade_activity = (
            paper_trader.process_scan(
                production_analyzed_tokens,
                score_threshold=runtime_score_threshold,
            )
        )

        print(f"[PAPER TIMING] primary_process_scan done elapsed={time.monotonic() - _paper_step_started:.2f}s", flush=True)
        _paper_step_started = time.monotonic()
        print("[PAPER TIMING] primary_summary start", flush=True)
        paper_summary = (
            paper_trader.summary()
        )

        print(f"[PAPER TIMING] primary_summary done elapsed={time.monotonic() - _paper_step_started:.2f}s", flush=True)
        _paper_step_started = time.monotonic()
        print("[PAPER TIMING] proposal_dataset start", flush=True)
        try:
            proposal_selection_dataset = (
                build_proposal_selection_dataset(
                    paper_summary[
                        "closed_trades"
                    ]
                )
            )
        except LearningDataSafeguardError:
            proposal_selection_dataset = None

        print(f"[PAPER TIMING] proposal_dataset done elapsed={time.monotonic() - _paper_step_started:.2f}s", flush=True)
        test_champion_activity = []
        test_champion_summary = None
        challenger_final_result = None

        challenger_activity = []
        challenger_summary = None

        if (
            test_champion_trader is not None
            and challenger_trader is not None
            and challenger_test_state
            is not None
            and challenger_test_state.get(
                "status"
            )
            in {
                TEST_STATUS_TESTING,
                TEST_STATUS_DRAINING,
            }
        ):
            expected_champion_threshold = int(
                challenger_test_state[
                    "champion_parameters"
                ]["score_threshold"]
            )

            if (
                expected_champion_threshold
                != runtime_score_threshold
            ):
                raise RuntimeError(
                    "Challenger test configuration "
                    "mismatch: test expects Champion "
                    f"threshold "
                    f"{expected_champion_threshold}, "
                    f"but scanner uses "
                    f"{runtime_score_threshold}."
                )

            challenger_threshold = int(
                challenger_test_state[
                    "challenger_parameters"
                ]["score_threshold"]
            )

            current_test_status = (
                challenger_test_state.get(
                    "status"
                )
            )

            challenger_observation_result = None

            if current_test_status == TEST_STATUS_TESTING:
                challenger_observation_result = (
                    record_challenger_observations(
                        production_analyzed_tokens
                    )
                )

            admitted_entry_addresses = set()

            if (
                challenger_observation_result
                is not None
            ):
                admitted_entry_addresses = set(
                    challenger_observation_result.get(
                        "admitted_addresses",
                        [],
                    )
                )

            allow_experimental_entries = (
                current_test_status == TEST_STATUS_TESTING
                and bool(
                    admitted_entry_addresses
                )
            )

            test_champion_activity = (
                test_champion_trader.process_scan(
                    production_analyzed_tokens,
                    score_threshold=(
                        expected_champion_threshold
                    ),
                    allowed_entry_addresses=(
                        admitted_entry_addresses
                    ),
                    allow_new_entries=(
                        allow_experimental_entries
                    ),
                )
            )

            test_champion_summary = (
                test_champion_trader.summary()
            )

            challenger_activity = (
                challenger_trader.process_scan(
                    production_analyzed_tokens,
                    score_threshold=(
                        challenger_threshold
                    ),
                    allowed_entry_addresses=(
                        admitted_entry_addresses
                    ),
                    allow_new_entries=(
                        allow_experimental_entries
                    ),
                )
            )

            challenger_summary = (
                challenger_trader.summary()
            )

            challenger_drain_state = (
                update_challenger_drain_state(
                    test_champion_summary,
                    challenger_summary,
                )
            )

            challenger_final_result = (
                finalize_challenger_test_if_ready(
                    test_champion_summary,
                    challenger_summary,
                )
            )

        if (
            challenger_final_result is not None
            or (
                challenger_test_state is not None
                and challenger_test_state.get("status")
                == TEST_STATUS_EVALUATION_READY
            )
        ):
            challenger_decision_result = (
                decide_challenger_test_if_ready()
            )

        if test_champion_summary is not None:
            print()
            print(
                "🏆 TEST CHAMPION PORTFOLIO"
            )
            print(
                "Threshold:",
                expected_champion_threshold,
            )
            print(
                "Virtual balance:",
                f"${test_champion_summary['virtual_balance']:,.2f}",
            )
            print(
                "Open positions:",
                len(
                    test_champion_summary[
                        "open_positions"
                    ]
                ),
            )
            print(
                "Closed trades:",
                len(
                    test_champion_summary[
                        "closed_trades"
                    ]
                ),
            )
        
        if challenger_summary is not None:
            print()
            print(
                "🧪 AUTOMATIC CHALLENGER TEST"
            )

            print(
                "Test ID:",
                challenger_test_state[
                    "test_id"
                ],
            )

            print(
                "Champion threshold:",
                runtime_score_threshold,
            )

            print(
                "Challenger threshold:",
                challenger_threshold,
            )

            print(
                "Challenger version:",
                challenger_trader.strategy_version,
            )

            print(
                "Virtual balance:",
                f"${challenger_summary['virtual_balance']:,.2f}",
            )

            print(
                "Open positions:",
                len(
                    challenger_summary[
                        "open_positions"
                    ]
                ),
            )

            print(
                "Closed trades:",
                len(
                    challenger_summary[
                        "closed_trades"
                    ]
                ),
            )

            if (
                challenger_observation_result
                is not None
            ):
                print(
                    "New observations:",
                    challenger_observation_result[
                        "added"
                    ],
                )

                print(
                    "Test observations:",
                    challenger_observation_result[
                        "observations"
                    ],
                    "/",
                    challenger_test_state[
                        "minimum_observations"
                    ],
                )

                print(
                    "Champion passes:",
                    challenger_observation_result[
                        "champion_passes"
                    ],
                )

                print(
                    "Challenger passes:",
                    challenger_observation_result[
                        "challenger_passes"
                    ],
                )

                print(
                    "Agreements:",
                    challenger_observation_result[
                        "agreements"
                    ],
                )

                print(
                    "Differences:",
                    challenger_observation_result[
                        "differences"
                    ],
                )

                print(
                    "Ready for evaluation:",
                    challenger_observation_result[
                        "ready_for_evaluation"
                    ],
                )

            if challenger_activity:
                print()
                print(
                    "Challenger activity:"
                )

                for activity_item in (
                    challenger_activity
                ):
                    print(
                        "-",
                        activity_item,
                    )

        _paper_step_started = time.monotonic()
        print("[PAPER TIMING] learning_evaluation start", flush=True)
        learning_evaluation = (
            evaluate_and_record_learning(
                champion_version=(
                    paper_trader.strategy_version
                ),
                current_parameters={
                    "score_threshold": (
                        runtime_score_threshold
                    ),
                    "stop_loss_pct": (
                        runtime_stop_loss_pct
                    ),
                    "take_profit_pct": (
                        runtime_take_profit_pct
                    ),
                },
                paper_summary=paper_summary,
                selection_dataset=(
                    proposal_selection_dataset
                ),
            )
        )

        print(f"[PAPER TIMING] learning_evaluation done elapsed={time.monotonic() - _paper_step_started:.2f}s", flush=True)
        strategy_proposal = (
            learning_evaluation[
                "proposal"
            ]
        )

        if strategy_proposal is not None:
            print()
            print(
                "🧠 NEW AUTOMATIC "
                "STRATEGY PROPOSAL"
            )

            print(
                "Champion:",
                strategy_proposal[
                    "champion_version"
                ],
            )

            print(
                "Proposed parameters:",
                strategy_proposal[
                    "proposed_parameters"
                ],
            )

            print(
                "Status:",
                strategy_proposal[
                    "status"
                ],
            )

        print()
        print(
            "📋 PAPER-TRADING ACTIVITY"
        )
        print(
            "========================="
        )

        if trade_activity:

            for activity in trade_activity:
                print(activity)

        else:
            print(
                "No simulated entries or "
                "exits this scan."
            )

        print_portfolio_summary(
            paper_trader
        )

    except (
        PaperTradingError,
        RuntimeError,
    ) as error:

        print()
        print(
            "❌ Paper trading update failed:"
        )
        print(error)

print(f"[POSTSCAN TIMING] paper_trading done elapsed={time.monotonic() - _post_stage_started:.2f}s", flush=True)