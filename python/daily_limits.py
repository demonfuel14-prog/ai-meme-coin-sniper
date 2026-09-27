import os
import json
from pathlib import Path
from python.storage_paths import data_path
from datetime import datetime
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

from python.notifications import send_discord_alert

load_dotenv()
TRADING_TIMEZONE = ZoneInfo("America/Chicago")

STATE_FILE = data_path(
    "daily_limit_state.json"
)

DAILY_TP_USD = float(os.getenv("DAILY_TP_USD", "1000"))
DAILY_SL_USD = float(os.getenv("DAILY_SL_USD", "-200"))

def get_daily_limits():
    return {
        "take_profit": DAILY_TP_USD,
        "stop_loss": DAILY_SL_USD,
    }

def calculate_daily_realized_pnl(closed_trades):
    today = datetime.now(TRADING_TIMEZONE).date()
    total_pnl = 0.0

    for trade in closed_trades:
        closed_at = trade.get("closed_at")

        if not closed_at:
            continue

        try:
            closed_time = datetime.fromisoformat(
                closed_at
            )

            if closed_time.tzinfo is None:
                closed_time = closed_time.replace(
                    tzinfo=TRADING_TIMEZONE
                )
            else:
                closed_time = closed_time.astimezone(
                    TRADING_TIMEZONE
                )

            if closed_time.date() == today:
                total_pnl += float(
                    trade.get(
                        "realized_pnl_usd",
                        0,
                    )
                )

        except (ValueError, TypeError):
            continue

    return total_pnl

def check_daily_limit(closed_trades):
    daily_pnl = calculate_daily_realized_pnl(closed_trades)

    if daily_pnl >= DAILY_TP_USD:
        return "take_profit"

    if daily_pnl <= DAILY_SL_USD:
        return "stop_loss"

    return None

def send_daily_limit_alert(limit_type, daily_pnl):
    if limit_type == "take_profit":
        return send_discord_alert(
            "🎯 **DAILY TAKE PROFIT REACHED**\n"
            f"Today's simulated realized P/L: ${daily_pnl:.2f}\n"
            f"Daily TP: ${DAILY_TP_USD:.2f}\n"
            "🟡 New simulated entries are now BLOCKED.\n"
            "Existing positions will continue exit management."
        )

    if limit_type == "stop_loss":
        return send_discord_alert(
            "🛑 **DAILY STOP LOSS REACHED**\n"
            f"Today's simulated realized P/L: ${daily_pnl:.2f}\n"
            f"Daily SL: ${DAILY_SL_USD:.2f}\n"
            "🔴 New simulated entries are now BLOCKED.\n"
            "Existing positions will continue exit management."
        )

    return False

def load_daily_limit_state():
    try:
        if STATE_FILE.exists():
            with STATE_FILE.open("r", encoding="utf-8") as file:
                return json.load(file)
    except (OSError, json.JSONDecodeError):
        pass

    return {}

def save_daily_limit_state(state):
    try:
        with STATE_FILE.open("w", encoding="utf-8") as file:
            json.dump(state, file, indent=2)
    except OSError as error:
        print(f"Daily limit state save failed: {error}")

def notify_daily_limit_once(limit_type, daily_pnl):
    today = datetime.now(
        TRADING_TIMEZONE
    ).date().isoformat()

    if limit_type == "take_profit":
        limit_value = DAILY_TP_USD
    elif limit_type == "stop_loss":
        limit_value = DAILY_SL_USD
    else:
        return False

    state = load_daily_limit_state()

    if (
        state.get("date") == today
        and state.get("limit_type") == limit_type
        and state.get("limit_value") == limit_value
    ):
        return False

    notification_sent = send_daily_limit_alert(
        limit_type,
        daily_pnl,
    )

    if not notification_sent:
        return False

    save_daily_limit_state({
        "date": today,
        "limit_type": limit_type,
        "limit_value": limit_value,
    })

    return True