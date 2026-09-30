from __future__ import annotations

from pathlib import Path
from typing import Any


PHASE17_INVENTORY_VERSION = "phase17_security_inventory_v1"


def audit_security_surface() -> dict[str, Any]:
    run_bot = Path("run_bot.py").read_text(encoding="utf-8-sig")
    phase16 = Path("python/phase16_monitoring.py").read_text(
        encoding="utf-8-sig"
    )

    return {
        "version": PHASE17_INVENTORY_VERSION,
        "railway_health": '@app.get("/health")' in run_bot,
        "phase15_health": '@app.get("/phase15/health")' in run_bot,
        "phase16_monitoring": '@app.get("/phase16/monitoring")' in run_bot,
        "heartbeat_environment_secret": (
            'os.environ.get(\n    "HEARTBEAT_URL"' in run_bot
        ),
        "phase15_preflight": "initialize_production_runtime()" in run_bot,
        "phase16_monitoring_init": (
            "initialize_phase16_monitoring(" in run_bot
        ),
        "rollover_context_loader": (
            "perform_startup_rollover_if_requested" in run_bot
        ),
        "graceful_shutdown": (
            "production_shutdown_requested()" in run_bot
            and "production_shutdown_wait(" in run_bot
        ),
        "phase16_secret_safe": "HEARTBEAT_URL" not in phase16,
        "simulation_only": True,
        "automatic_champion_promotion_allowed": False,
        "real_money_execution_allowed": False,
    }