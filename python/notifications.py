import os
import requests
from dotenv import load_dotenv

load_dotenv()

DISCORD_WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL")


def send_discord_alert(message):
    if not DISCORD_WEBHOOK_URL:
        print("Discord notification skipped: webhook URL not configured.")
        return False

    try:
        response = requests.post(
            DISCORD_WEBHOOK_URL,
            json={"content": message},
            timeout=10,
        )
        response.raise_for_status()
        return True

    except requests.RequestException as error:
        print(f"Discord notification failed: {error}")
        return False