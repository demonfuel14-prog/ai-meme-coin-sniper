from __future__ import annotations

from pathlib import Path
from typing import Any

MONITORING_INVENTORY_VERSION = "phase16_monitoring_inventory_v1"


def audit_monitoring_source(source: str) -> dict[str, Any]:
    return {
        "version": MONITORING_INVENTORY_VERSION,
        "heartbeat_url_env": 'os.environ.get(\n    "HEARTBEAT_URL"' in source,
        "heartbeat_sender": "def send_heartbeat():" in source,
        "heartbeat_after_success": "send_heartbeat()" in source,
        "runtime_state_monitor": "load_runtime_state" in source,
        "phase15_health_endpoint": '@app.get("/phase15/health")' in source,
        "railway_health_endpoint": '@app.get("/health")' in source,
        "discord_sender": "send_discord_alert" in source,
        "production_preflight": "initialize_production_runtime()" in source,
        "simulation_only_banner": "Simulation-only mode" in source,
    }


def audit_run_bot(path: Path = Path("run_bot.py")) -> dict[str, Any]:
    return audit_monitoring_source(path.read_text(encoding="utf-8-sig"))