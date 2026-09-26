import json
from pathlib import Path
from python.storage_paths import data_path

try:
    from python.notifications import send_discord_alert
except ModuleNotFoundError:
    from notifications import send_discord_alert


STOP_STATE_PATH = data_path(
    "emergency_stop_state.json"
)


def is_emergency_stop_active():
    """Return True when new simulated entries should be blocked."""

    if not STOP_STATE_PATH.exists():
        return False

    try:
        with STOP_STATE_PATH.open("r", encoding="utf-8") as state_file:
            state = json.load(state_file)

        return bool(state.get("emergency_stop", False))

    except (OSError, json.JSONDecodeError):
        # Fail safe: if the stop-state file cannot be trusted,
        # block new simulated entries.
        return True

def activate_emergency_stop():
    """Activate the emergency stop and block new simulated entries."""

    state = {
        "emergency_stop": True,
    }

    with STOP_STATE_PATH.open("w", encoding="utf-8") as state_file:
        json.dump(state, state_file, indent=2)

    send_discord_alert(
        "🚨 **EMERGENCY STOP CONFIRMED**\n"
        "🔴 New simulated entries: BLOCKED\n"
        "Existing positions will continue exit management.\n"
        "Emergency stop successfully activated."
    )

    return True

def deactivate_emergency_stop():
    """Deactivate the emergency stop and allow simulated entries again."""

    state = {
        "emergency_stop": False,
    }

    with STOP_STATE_PATH.open("w", encoding="utf-8") as state_file:
        json.dump(state, state_file, indent=2)

    send_discord_alert(
        "🟢 **TRADING RESUMED**\n"
        "Emergency stop has been deactivated.\n"
        "🟢 New simulated entries are allowed again."
)

    return True