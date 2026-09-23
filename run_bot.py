import subprocess
import sys
import threading
import time

from dashboard import app
from python.notifications import send_discord_alert


SCAN_INTERVAL_SECONDS = 60


def run_scanner():
    """Run the existing scanner once."""
    print()
    print("🔎 Starting scheduled scan...")

    try:
        result = subprocess.run(
            [sys.executable, "main.py"],
            check=False,
        )

        if result.returncode == 0:
            print("✅ Scheduled scan complete.")
        else:
            print(
                f"⚠️ Scanner finished with exit code "
                f"{result.returncode}."
            )

            send_discord_alert(
                "🚨 **SCANNER ERROR**\n"
                "A scheduled scan failed.\n"
                f"Exit code: {result.returncode}\n"
                "⚠️ Check the bot."
        )

    except Exception as error:
        print("❌ Scanner error:")
        print(error)

        send_discord_alert(
            "🚨 **SCANNER EXCEPTION**\n"
            "The scanner encountered an unexpected error.\n"
            f"Error: {error}\n"
            "⚠️ Check the bot."
        )


def scanner_loop():
    """Continuously run the scanner every 60 seconds."""

    while True:
        run_scanner()

        print(
            f"⏳ Next scan in "
            f"{SCAN_INTERVAL_SECONDS} seconds..."
        )

        time.sleep(SCAN_INTERVAL_SECONDS)


if __name__ == "__main__":

    send_discord_alert(
        "🟢 **BOT STARTED**\n"
        "AI Meme Coin Sniper simulation is now running.\n"
        f"Scanner interval: {SCAN_INTERVAL_SECONDS} seconds"
    )

    print("🚀 AI MEME COIN SNIPER")
    print("======================")
    print("Simulation-only mode")
    print()
    print(
        f"Automatic scanner interval: "
        f"{SCAN_INTERVAL_SECONDS} seconds"
    )
    print("Dashboard port: 5000")
    print()

    scanner_thread = threading.Thread(
        target=scanner_loop,
        daemon=True,
    )

    scanner_thread.start()

    try:
        app.run(
            host="0.0.0.0",
            port=5000,
            debug=False,
            use_reloader=False,
        )

    except Exception as error:
        send_discord_alert(
            "🚨 **BOT CRASHED**\n"
            "AI Meme Coin Sniper stopped unexpectedly.\n"
            f"Error: {error}\n"
            "🔴 Check the bot immediately."
        )
        raise