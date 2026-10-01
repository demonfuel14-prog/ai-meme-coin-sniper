import json
import math
import os
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

from python.notifications import send_discord_alert
from python.storage_paths import data_path


load_dotenv()

TRADING_TIMEZONE = ZoneInfo("America/Chicago")

STATE_FILE = data_path(
    "daily_limit_state.json"
)

CONFIG_FILE = data_path(
    "daily_limit_config.json"
)

# Environment values remain the safe compatibility defaults.
# Dashboard changes are stored separately in CONFIG_FILE so the
# existing daily notification state keeps its original purpose.
DAILY_TP_USD = float(
    os.getenv(
        "DAILY_TP_USD",
        "1000",
    )
)

DAILY_SL_USD = float(
    os.getenv(
        "DAILY_SL_USD",
        "-200",
    )
)


def _finite_number(value, field_name):
    try:
        number = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError(
            f"{field_name} must be a number."
        ) from error

    if not math.isfinite(number):
        raise ValueError(
            f"{field_name} must be finite."
        )

    return number


def _validate_limits(take_profit, stop_loss):
    take_profit = _finite_number(
        take_profit,
        "Daily take profit",
    )

    stop_loss = _finite_number(
        stop_loss,
        "Daily stop loss",
    )

    if take_profit <= 0:
        raise ValueError(
            "Daily take profit must be greater than $0."
        )

    if stop_loss >= 0:
        raise ValueError(
            "Daily stop loss must be below $0."
        )

    return {
        "take_profit": take_profit,
        "stop_loss": stop_loss,
    }


def _default_limits():
    return _validate_limits(
        DAILY_TP_USD,
        DAILY_SL_USD,
    )


def load_daily_limit_config():
    try:
        if CONFIG_FILE.exists():
            with CONFIG_FILE.open(
                "r",
                encoding="utf-8",
            ) as file:
                payload = json.load(file)

            if isinstance(payload, dict):
                return _validate_limits(
                    payload.get(
                        "take_profit",
                        DAILY_TP_USD,
                    ),
                    payload.get(
                        "stop_loss",
                        DAILY_SL_USD,
                    ),
                )

    except (
        OSError,
        json.JSONDecodeError,
        TypeError,
        ValueError,
    ):
        pass

    return _default_limits()


def get_daily_limits():
    return load_daily_limit_config()


def update_daily_limits(
    take_profit,
    stop_loss,
):
    limits = _validate_limits(
        take_profit,
        stop_loss,
    )

    payload = {
        "version": 1,
        "take_profit": limits["take_profit"],
        "stop_loss": limits["stop_loss"],
        "updated_at": datetime.now(
            TRADING_TIMEZONE
        ).isoformat(),
    }

    CONFIG_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_path = CONFIG_FILE.with_name(
        CONFIG_FILE.name + ".tmp"
    )

    try:
        temporary_path.write_text(
            json.dumps(
                payload,
                indent=2,
            ) + "\n",
            encoding="utf-8",
        )

        os.replace(
            temporary_path,
            CONFIG_FILE,
        )

    except OSError as error:
        try:
            temporary_path.unlink(
                missing_ok=True
            )
        except OSError:
            pass

        raise OSError(
            "Could not persist daily-limit configuration."
        ) from error

    return limits


def calculate_daily_realized_pnl(closed_trades):
    today = datetime.now(
        TRADING_TIMEZONE
    ).date()

    total_pnl = 0.0

    for trade in closed_trades:
        closed_at = trade.get(
            "closed_at"
        )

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

        except (
            ValueError,
            TypeError,
        ):
            continue

    return total_pnl


def check_daily_limit(closed_trades):
    daily_pnl = (
        calculate_daily_realized_pnl(
            closed_trades
        )
    )

    limits = get_daily_limits()

    if (
        daily_pnl
        >= limits["take_profit"]
    ):
        return "take_profit"

    if (
        daily_pnl
        <= limits["stop_loss"]
    ):
        return "stop_loss"

    return None


def send_daily_limit_alert(
    limit_type,
    daily_pnl,
):
    limits = get_daily_limits()

    if limit_type == "take_profit":
        return send_discord_alert(
            "\U0001F3AF **DAILY TAKE PROFIT REACHED**\n"
            f"Today's simulated realized P/L: ${daily_pnl:.2f}\n"
            f"Daily TP: ${limits['take_profit']:.2f}\n"
            "\U0001F7E1 New simulated entries are now BLOCKED.\n"
            "Existing positions will continue exit management."
        )

    if limit_type == "stop_loss":
        return send_discord_alert(
            "\U0001F6D1 **DAILY STOP LOSS REACHED**\n"
            f"Today's simulated realized P/L: ${daily_pnl:.2f}\n"
            f"Daily SL: ${limits['stop_loss']:.2f}\n"
            "\U0001F534 New simulated entries are now BLOCKED.\n"
            "Existing positions will continue exit management."
        )

    return False


def load_daily_limit_state():
    try:
        if STATE_FILE.exists():
            with STATE_FILE.open(
                "r",
                encoding="utf-8",
            ) as file:
                state = json.load(file)

            if isinstance(
                state,
                dict,
            ):
                return state

    except (
        OSError,
        json.JSONDecodeError,
    ):
        pass

    return {}


def save_daily_limit_state(state):
    temporary_path = STATE_FILE.with_name(
        STATE_FILE.name + ".tmp"
    )

    try:
        STATE_FILE.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        temporary_path.write_text(
            json.dumps(
                state,
                indent=2,
            ) + "\n",
            encoding="utf-8",
        )

        os.replace(
            temporary_path,
            STATE_FILE,
        )

        return True

    except OSError as error:
        try:
            temporary_path.unlink(
                missing_ok=True
            )
        except OSError:
            pass

        print(
            "Daily limit state save failed: "
            f"{error}"
        )

        return False


def notify_daily_limit_once(
    limit_type,
    daily_pnl,
):
    today = datetime.now(
        TRADING_TIMEZONE
    ).date().isoformat()

    limits = get_daily_limits()

    if limit_type == "take_profit":
        limit_value = (
            limits["take_profit"]
        )

    elif limit_type == "stop_loss":
        limit_value = (
            limits["stop_loss"]
        )

    else:
        return False

    state = load_daily_limit_state()

    if (
        state.get("date") == today
        and state.get(
            "limit_type"
        ) == limit_type
        and state.get(
            "limit_value"
        ) == limit_value
    ):
        return False

    notification_sent = (
        send_daily_limit_alert(
            limit_type,
            daily_pnl,
        )
    )

    if not notification_sent:
        return False

    save_daily_limit_state({
        "date": today,
        "limit_type": limit_type,
        "limit_value": limit_value,
    })

    return True
