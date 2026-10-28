"""Local Solana token scanner and paper-trading agent. No live wallet execution."""
from __future__ import annotations

import json
import logging
import os
import signal
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv

load_dotenv()
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)
STATE_FILE = DATA_DIR / "state.json"
TRADES_FILE = DATA_DIR / "trades.json"
PROFILES_URL = "https://api.dexscreener.com/token-profiles/latest/v1"
PAIR_URL = "https://api.dexscreener.com/token-pairs/v1/solana/{}"
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "LocalSolanaPaperAgent/0.1"})
RUNNING = True

SCAN_INTERVAL = max(30, int(os.getenv("SCAN_INTERVAL_SECONDS", "60")))
MAX_POSITIONS = max(1, int(os.getenv("MAX_POSITIONS", "5")))
STARTING_CASH = max(1.0, float(os.getenv("STARTING_CASH_USD", "1000")))
POSITION_SIZE = max(1.0, float(os.getenv("POSITION_SIZE_USD", "20")))
MIN_SCORE = int(os.getenv("MIN_SCORE", "60"))
MIN_LIQUIDITY = float(os.getenv("MIN_LIQUIDITY_USD", "15000"))
MIN_VOLUME = float(os.getenv("MIN_VOLUME_24H_USD", "25000"))
MIN_TXNS = int(os.getenv("MIN_TXNS_24H", "40"))
MAX_AGE_HOURS = float(os.getenv("MAX_TOKEN_AGE_HOURS", "72"))
STOP_LOSS = float(os.getenv("STOP_LOSS_PCT", "10")) / 100
TAKE_PROFIT = float(os.getenv("TAKE_PROFIT_PCT", "20")) / 100
MAX_DAILY_LOSS = float(os.getenv("MAX_DAILY_LOSS_USD", "50"))

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("solana-agent")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_json(path: Path, fallback: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return fallback


def save_json(path: Path, value: Any) -> None:
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, indent=2), encoding="utf-8")
    temp.replace(path)


def initial_state() -> dict[str, Any]:
    return {
        "mode": "PAPER_ONLY",
        "starting_cash_usd": STARTING_CASH,
        "cash_usd": STARTING_CASH,
        "positions": {},
        "daily_realized_pnl_usd": 0.0,
        "daily_date_utc": datetime.now(timezone.utc).date().isoformat(),
        "last_scan": None,
        "scan_count": 0,
    }


def get_state() -> dict[str, Any]:
    state = load_json(STATE_FILE, initial_state())
    # Fail closed if state is malformed or from a different mode.
    if not isinstance(state, dict) or state.get("mode") != "PAPER_ONLY":
        log.error("State invalid; starting fresh paper state.")
        state = initial_state()
    state.setdefault("positions", {})
    state.setdefault("cash_usd", STARTING_CASH)
    state.setdefault("daily_realized_pnl_usd", 0.0)
    today = datetime.now(timezone.utc).date().isoformat()
    if state.get("daily_date_utc") != today:
        state["daily_date_utc"] = today
        state["daily_realized_pnl_usd"] = 0.0
    return state


def fetch_profiles() -> list[dict[str, Any]]:
    response = SESSION.get(PROFILES_URL, timeout=15)
    response.raise_for_status()
    payload = response.json()
    return payload if isinstance(payload, list) else []


def fetch_pairs(token_address: str) -> list[dict[str, Any]]:
    response = SESSION.get(PAIR_URL.format(token_address), timeout=15)
    if response.status_code == 429:
        log.warning("DexScreener rate limit reached; pausing this lookup.")
        return []
    response.raise_for_status()
    payload = response.json()
    return payload if isinstance(payload, list) else []


def token_age_hours(pair: dict[str, Any]) -> float | None:
    created = pair.get("pairCreatedAt")
    if not isinstance(created, (int, float)):
        return None
    return max(0.0, (time.time() * 1000 - created) / 3_600_000)


def score_pair(pair: dict[str, Any]) -> tuple[int, list[str]]:
    """Conservative heuristic score (0-100); not an AI prediction."""
    score = 0
    reasons: list[str] = []
    liquidity = float((pair.get("liquidity") or {}).get("usd") or 0)
    volume = float((pair.get("volume") or {}).get("h24") or 0)
    txns = pair.get("txns") or {}
    h24 = txns.get("h24") or {}
    buys, sells = int(h24.get("buys") or 0), int(h24.get("sells") or 0)
    total_txns = buys + sells
    change = float((pair.get("priceChange") or {}).get("h1") or 0)
    age = token_age_hours(pair)

    if liquidity >= MIN_LIQUIDITY:
        score += 25
        reasons.append("liquidity_ok")
    if volume >= MIN_VOLUME:
        score += 25
        reasons.append("volume_ok")
    if total_txns >= MIN_TXNS:
        score += 20
        reasons.append("activity_ok")
    if buys > 0 and sells > 0 and buys / max(1, sells) >= 1.05:
        score += 10
        reasons.append("buy_pressure")
    if -15 <= change <= 35:
        score += 10
        reasons.append("1h_change_in_range")
    if age is not None and age <= MAX_AGE_HOURS:
        score += 10
        reasons.append("age_ok")
    return score, reasons


def append_trade(trade: dict[str, Any]) -> None:
    trades = load_json(TRADES_FILE, [])
    if not isinstance(trades, list):
        trades = []
    trades.append(trade)
    save_json(TRADES_FILE, trades[-5000:])


def mark_positions(state: dict[str, Any], prices: dict[str, float]) -> None:
    positions = state["positions"]
    for address in list(positions):
        position = positions[address]
        price = prices.get(address)
        if not price or price <= 0:
            continue
        entry = float(position["entry_price"])
        change = price / entry - 1
        position["last_price"] = price
        position["unrealized_pnl_usd"] = round(float(position["quantity"]) * (price - entry), 4)
        reason = "stop_loss" if change <= -STOP_LOSS else "take_profit" if change >= TAKE_PROFIT else None
        if not reason:
            continue
        quantity = float(position["quantity"])
        proceeds = quantity * price
        pnl = proceeds - float(position["cost_usd"])
        state["cash_usd"] = round(float(state["cash_usd"]) + proceeds, 4)
        state["daily_realized_pnl_usd"] = round(float(state["daily_realized_pnl_usd"]) + pnl, 4)
        append_trade({
            "time": utc_now(), "side": "PAPER_SELL", "address": address,
            "symbol": position.get("symbol"), "price": price, "quantity": quantity,
            "proceeds_usd": round(proceeds, 4), "realized_pnl_usd": round(pnl, 4),
            "reason": reason,
        })
        log.info("PAPER SELL %s reason=%s PnL=$%.2f", position.get("symbol", address[:6]), reason, pnl)
        del positions[address]


def run_once(state: dict[str, Any]) -> None:
    try:
        profiles = fetch_profiles()
    except (requests.RequestException, ValueError) as exc:
        log.warning("Profile feed unavailable: %s", exc)
        return

    candidates: dict[str, dict[str, Any]] = {}
    for profile in profiles:
        if profile.get("chainId") != "solana":
            continue
        address = profile.get("tokenAddress")
        if not isinstance(address, str) or len(address) < 32 or address in state["positions"]:
            continue
        candidates[address] = profile

    prices: dict[str, float] = {}
    ranked: list[tuple[int, str, dict[str, Any], list[str]]] = []
    # Limit lookups per cycle to reduce load and respect public API rate limits.
    for index, (address, profile) in enumerate(list(candidates.items())[:12]):
        try:
            pairs = fetch_pairs(address)
            time.sleep(0.25)
        except (requests.RequestException, ValueError) as exc:
            log.debug("Pair lookup failed for %s: %s", address[:8], exc)
            continue
        sol_pairs = [
            pair for pair in pairs
            if pair.get("chainId") == "solana"
            and isinstance(pair.get("priceUsd"), str)
            and float(pair.get("priceUsd") or 0) > 0
        ]
        if not sol_pairs:
            continue
        # Prefer the most liquid pair, not simply the first API result.
        pair = max(sol_pairs, key=lambda p: float((p.get("liquidity") or {}).get("usd") or 0))
        price = float(pair["priceUsd"])
        prices[address] = price
        score, reasons = score_pair(pair)
        liquidity = float((pair.get("liquidity") or {}).get("usd") or 0)
        volume = float((pair.get("volume") or {}).get("h24") or 0)
        age = token_age_hours(pair)
        txns = pair.get("txns") or {}
        h24 = txns.get("h24") or {}
        activity = int(h24.get("buys") or 0) + int(h24.get("sells") or 0)
        # Hard filters override the score.
        if liquidity < MIN_LIQUIDITY or volume < MIN_VOLUME or activity < MIN_TXNS:
            continue
        if age is None or age > MAX_AGE_HOURS:
            continue
        ranked.append((score, address, pair, reasons))

    # Refresh prices for already-open positions as well; otherwise stop-loss/take-profit
    # checks would only run when a token happens to reappear in the latest profile feed.
    for address in list(state["positions"]):
        if address in prices:
            continue
        try:
            pairs = fetch_pairs(address)
            time.sleep(0.25)
            sol_pairs = [
                pair for pair in pairs
                if pair.get("chainId") == "solana"
                and isinstance(pair.get("priceUsd"), str)
                and float(pair.get("priceUsd") or 0) > 0
            ]
            if sol_pairs:
                pair = max(sol_pairs, key=lambda p: float((p.get("liquidity") or {}).get("usd") or 0))
                prices[address] = float(pair["priceUsd"])
        except (requests.RequestException, ValueError) as exc:
            log.debug("Open-position price refresh failed for %s: %s", address[:8], exc)

    mark_positions(state, prices)
    ranked.sort(key=lambda item: item[0], reverse=True)

    daily_stop = float(state["daily_realized_pnl_usd"]) <= -MAX_DAILY_LOSS
    if daily_stop:
        log.warning("Daily loss limit reached; new paper entries disabled until next UTC day.")

    for score, address, pair, reasons in ranked:
        if daily_stop or score < MIN_SCORE or len(state["positions"]) >= MAX_POSITIONS:
            break
        if address in state["positions"] or float(state["cash_usd"]) < POSITION_SIZE:
            continue
        price = float(pair["priceUsd"])
        if price <= 0:
            continue
        cost = min(POSITION_SIZE, float(state["cash_usd"]))
        quantity = cost / price
        state["cash_usd"] = round(float(state["cash_usd"]) - cost, 4)
        state["positions"][address] = {
            "address": address,
            "symbol": (pair.get("baseToken") or {}).get("symbol", "UNKNOWN"),
            "name": (pair.get("baseToken") or {}).get("name", "Unknown"),
            "entry_price": price, "last_price": price,
            "quantity": quantity, "cost_usd": cost,
            "opened_at": utc_now(), "score": score,
        }
        append_trade({
            "time": utc_now(), "side": "PAPER_BUY", "address": address,
            "symbol": state["positions"][address]["symbol"], "price": price,
            "quantity": quantity, "cost_usd": cost, "score": score, "reasons": reasons,
        })
        log.info("PAPER BUY %s score=%d cost=$%.2f", state["positions"][address]["symbol"], score, cost)

    state["last_scan"] = utc_now()
    state["scan_count"] = int(state.get("scan_count", 0)) + 1
    save_json(STATE_FILE, state)
    open_value = sum(float(p["quantity"]) * float(p.get("last_price", p["entry_price"])) for p in state["positions"].values())
    equity = float(state["cash_usd"]) + open_value
    log.info("Scan %d | cash=$%.2f | open=%d | equity≈$%.2f | candidates=%d",
             state["scan_count"], state["cash_usd"], len(state["positions"]), equity, len(ranked))


def stop_handler(signum: int, frame: Any) -> None:
    global RUNNING
    RUNNING = False
    log.info("Stop requested; finishing current cycle.")


def main() -> None:
    global RUNNING
    signal.signal(signal.SIGINT, stop_handler)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, stop_handler)
    state = get_state()
    log.warning("STARTED IN PAPER-ONLY MODE. No live trades or wallet keys are supported.")
    while RUNNING:
        started = time.monotonic()
        try:
            run_once(state)
        except Exception:
            log.exception("Unexpected scan error; continuing safely next cycle.")
        elapsed = time.monotonic() - started
        while RUNNING and elapsed < SCAN_INTERVAL:
            time.sleep(min(1, SCAN_INTERVAL - elapsed))
            elapsed = time.monotonic() - started
        state = get_state()


if __name__ == "__main__":
    main()
