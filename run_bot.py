import subprocess
import sys
import threading
import time
import os
from pathlib import Path

# Emergency production-volume recovery runs before project state imports.
from python.storage_emergency_recovery import recover_storage

_STORAGE_RECOVERY = recover_storage(os.environ.get("DATA_DIR", "python"))
print(f"Storage recovery: {_STORAGE_RECOVERY}", flush=True)
from python.foundry_fair_start_reset import maybe_run_foundry_fair_start_reset

import requests
from waitress import serve
from python.production_paper_rollover import (
    perform_startup_rollover_if_requested,
)

from python.notifications import send_discord_alert
from python.runtime_monitor import (
    load_runtime_state,
    mark_bot_started,
    mark_scan_started,
    mark_scan_success,
    mark_scan_failure,
    claim_startup_alert,
    release_startup_alert_claim,
)

from python.production_runtime_hardening import (
    build_runtime_readiness,
    initialize_production_runtime,
    production_shutdown_requested,
    production_shutdown_wait,
)
from python.phase16_monitoring import (
    initialize_phase16_monitoring,
    phase16_poll,
    phase16_scan_failure,
    phase16_scan_started,
    phase16_scan_success,
    phase16_startup_failure,
    phase16_status,
)
from python.phase17_security import (
    apply_security_headers,
    initialize_phase17_security,
    phase17_status,
    public_phase16_status,
)
from python.phase18_execution_interface import (
    ExecutionInterfaceSimulator,
    phase18_contract,
)

PHASE18_EXECUTION_INTERFACE = ExecutionInterfaceSimulator()

from python.phase19_acceptance import phase19_status
from python.phase20_safety_review import phase20_status
from python.phase21_overnight_research import start_worker, status as phase21_status
from python.phase22_winrate_intelligence import status as phase22_status
from python.phase23_evolution_engine import start_worker as start_phase23_worker
from python.foundry_runtime_orchestrator import (
    start_worker as start_foundry_worker,
    status as foundry_runtime_status,
)

SCANNER_TIMEOUT_SECONDS = int(
    os.environ.get(
        "SCANNER_TIMEOUT_SECONDS",
        "300",
    )
)

SCAN_INTERVAL_SECONDS = int(
    os.environ.get(
        "SCAN_INTERVAL_SECONDS",
        "60",
    )
)

PORT = int(
    os.environ.get(
        "PORT",
        "5000",
    )
)

HEARTBEAT_URL = os.environ.get(
    "HEARTBEAT_URL",
    "",
).strip()


def send_heartbeat():
    """
    Notify the external heartbeat monitor after a
    successful scanner cycle.

    Heartbeat failures never stop the bot.
    """

    if not HEARTBEAT_URL:
        print(
            "Heartbeat disabled: "
            "HEARTBEAT_URL is not configured."
        )
        return False

    try:
        response = requests.get(
            HEARTBEAT_URL,
            timeout=10,
        )

        response.raise_for_status()

        print(
            "External heartbeat sent successfully."
        )

        return True

    except requests.RequestException as error:
        print(
            "External heartbeat failed:",
            error,
        )

        return False


def run_scanner():
    mark_scan_started()
    phase16_scan_started()

    try:
        result = subprocess.run(
            [
                sys.executable,
                "main.py",
            ],
            check=False,
            timeout=SCANNER_TIMEOUT_SECONDS,
        )

        if result.returncode == 0:
            mark_scan_success()
            phase16_scan_success()
            send_heartbeat()
            return True

        error = (
            "Scanner exited with code "
            f"{result.returncode}"
        )

        print(error)
        mark_scan_failure(error)
        phase16_scan_failure(error)

        return False

    except subprocess.TimeoutExpired:
        error = (
            "Scanner exceeded the "
            f"{SCANNER_TIMEOUT_SECONDS}-second timeout."
        )

        print(error)
        mark_scan_failure(error)
        phase16_scan_failure(error)

        return False

    except Exception as error:
        print(
            "Scanner execution failed:",
            error,
        )

        mark_scan_failure(
            str(error)
        )
        phase16_scan_failure(str(error))

        return False


def scanner_loop():
    """Continuously run the scanner."""

    while not production_shutdown_requested():
        try:
            run_scanner()

        except Exception as error:
            print(
                "Scanner loop recovered "
                "from error:",
                error,
            )

            mark_scan_failure(
                str(error)
            )
            phase16_scan_failure(str(error))

        phase16_poll()

        print(
            f"Next scan in "
            f"{SCAN_INTERVAL_SECONDS} seconds..."
        )

        production_shutdown_wait(
            SCAN_INTERVAL_SECONDS
        )


if __name__ == "__main__":

    reset_result = maybe_run_foundry_fair_start_reset()
    print("Foundry fair-start reset:", reset_result.get("status", "complete"))

    start_worker()

    # Phase 24 Foundry supersedes the legacy Phase 23 continuous evolution
    # worker. Keep Phase 23 code/data available for historical evidence and
    # manual inspection, but do not continuously grow its archive in the
    # production process unless explicitly re-enabled.
    if os.environ.get("PHASE23_BACKGROUND_RESEARCH_ENABLED", "0") == "1":
        start_phase23_worker()
        print("Legacy Phase 23 background research: ENABLED")
    else:
        print("Legacy Phase 23 background research: DISABLED (Phase 24 authoritative)")

    try:
        initialize_production_runtime()
    except Exception as error:
        phase16_startup_failure(
            heartbeat_url=HEARTBEAT_URL,
            error=error,
            discord_sender=send_discord_alert,
        )
        raise

    initialize_phase16_monitoring(
        heartbeat_url=HEARTBEAT_URL,
        scan_interval_seconds=SCAN_INTERVAL_SECONDS,
        discord_sender=send_discord_alert,
    )

    try:
        initialize_phase17_security()
    except Exception as error:
        phase16_startup_failure(
            heartbeat_url=HEARTBEAT_URL,
            error=error,
            discord_sender=send_discord_alert,
        )
        raise

    rollover_result = perform_startup_rollover_if_requested(
        Path(__file__).with_name(
            "production_paper_rollover_request.json"
        )
    )

    validation_run_id = rollover_result.get(
        "validation_run_id"
    )

    if validation_run_id:
        os.environ["VALIDATION_RUN_ID"] = validation_run_id

    print(
        "Production paper epoch:",
        rollover_result.get("status"),
    )

    if rollover_result.get("new_epoch_id"):
        print(
            "Epoch ID:",
            rollover_result["new_epoch_id"],
        )

    if validation_run_id:
        print(
            "Validation run ID:",
            validation_run_id,
        )

    foundry_startup = start_foundry_worker()
    print(
        "Phase 24 Foundry orchestration:",
        foundry_startup.get("status"),
    )

    # Import the dashboard only after the production-paper
    # epoch has been resolved so validation readers inherit
    # the correct fresh validation namespace.
    from dashboard import app

    if claim_startup_alert():
        startup_alert_sent = send_discord_alert(
            "BOT STARTED\n"
            "AI Meme Coin Sniper simulation is now running.\n"
            f"Scanner interval: {SCAN_INTERVAL_SECONDS} seconds"
        )
        if not startup_alert_sent:
            release_startup_alert_claim()
    else:
        print(
            "Discord BOT STARTED alert suppressed: "
            "already sent for this deployment."
        )

    print("AI MEME COIN SNIPER")
    print("===================")
    print("Simulation-only mode")
    print()
    print(
        f"Automatic scanner interval: "
        f"{SCAN_INTERVAL_SECONDS} seconds"
    )
    print(f"Dashboard port: {PORT}")
    print(
        "External heartbeat: "
        + (
            "ENABLED"
            if HEARTBEAT_URL
            else "DISABLED"
        )
    )
    print()

    mark_bot_started()

    scanner_thread = threading.Thread(
        target=scanner_loop,
        daemon=True,
    )

    scanner_thread.start()

    @app.after_request
    def phase17_security_headers(response):
        return apply_security_headers(response)

    @app.get("/phase24/foundry")
    def phase24_foundry_status():
        report = foundry_runtime_status()
        return (
            report,
            200 if report.get("ready") else 503,
        )

    @app.get("/phase22/win-rate")
    def phase22_win_rate_status():
        return phase22_status(), 200

    @app.get("/phase21/research")
    def phase21_research_status():
        return phase21_status(), 200

    @app.get("/phase20/safety")
    def phase20_safety_status():
        report = phase20_status()
        return (
            report,
            200 if report["ready"] else 503,
        )

    @app.get("/phase19/acceptance")
    def phase19_acceptance_status():
        report = phase19_status()
        return (
            report,
            200 if report["ready"] else 503,
        )

    @app.get("/phase18/execution")
    def phase18_execution_status():
        report = PHASE18_EXECUTION_INTERFACE.status()
        contract = phase18_contract()
        report.update({
            "live_order_submission_allowed": contract["live_order_submission_allowed"],
            "wallet_integration_allowed": contract["wallet_integration_allowed"],
        })
        return (
            report,
            200 if report["ready"] else 503,
        )

    @app.get("/phase17/security")
    def phase17_security_status():
        report = phase17_status()
        return (
            report,
            200 if report["ready"] else 503,
        )

    @app.get("/phase16/monitoring")
    def phase16_monitoring_status():
        report = public_phase16_status(
            phase16_status()
        )
        return (
            report,
            200 if report["ready"] else 503,
        )

    @app.get("/phase15/health")
    def phase15_health():
        report = build_runtime_readiness(
            SCAN_INTERVAL_SECONDS
        )
        return (
            report,
            200 if report["ready"] else 503,
        )

    @app.get("/health")
    def health():
        state = load_runtime_state()

        failures = int(
            state.get(
                "consecutive_scan_failures",
                0,
            )
        )

        healthy = failures < 3

        return {
            "status": (
                "healthy"
                if healthy
                else "degraded"
            ),
            "bot_status": state.get(
                "bot_status",
                "UNKNOWN",
            ),
            "scanner_status": state.get(
                "scanner_status",
                "UNKNOWN",
            ),
            "last_scan_success_at": (
                state.get(
                    "last_scan_success_at"
                )
            ),
            "last_scan_error": state.get(
                "last_scan_error"
            ),
            "consecutive_scan_failures": (
                failures
            ),
        }, 200 if healthy else 503

    try:
        print(
            f"Production server listening "
            f"on port {PORT}"
        )

        # PHASE24_WAITRESS_STABILITY_BEGIN
        serve(
            app,
            host="0.0.0.0",
            port=PORT,

            # Modest worker headroom for dashboard requests.
            threads=int(
                os.environ.get(
                    "WAITRESS_THREADS",
                    "8",
                )
            ),

            # Deliberately keep the connection limit at 100.
            # The repair removes request amplification instead
            # of hiding it behind a larger connection ceiling.
            connection_limit=int(
                os.environ.get(
                    "WAITRESS_CONNECTION_LIMIT",
                    "100",
                )
            ),

            # Clean dead/idle browser channels much sooner than
            # the old Waitress defaults.
            cleanup_interval=int(
                os.environ.get(
                    "WAITRESS_CLEANUP_INTERVAL",
                    "10",
                )
            ),

            channel_timeout=int(
                os.environ.get(
                    "WAITRESS_CHANNEL_TIMEOUT",
                    "30",
                )
            ),
        )
        # PHASE24_WAITRESS_STABILITY_END

    except Exception as error:
        send_discord_alert(
            "BOT CRASHED\n"
            "AI Meme Coin Sniper stopped unexpectedly.\n"
            f"Error: {error}\n"
            "Check the bot immediately."
        )
        raise