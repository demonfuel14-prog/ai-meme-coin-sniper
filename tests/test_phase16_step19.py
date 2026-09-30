from pathlib import Path


def test_phase16_runtime_integration_preserves_phase15_and_adds_monitoring():
    source = Path("run_bot.py").read_text(encoding="utf-8-sig")
    required = (
        "from python.phase16_monitoring import (",
        "phase16_scan_started()",
        "phase16_scan_success()",
        "phase16_scan_failure(error)",
        "phase16_poll()",
        "phase16_startup_failure(",
        "initialize_phase16_monitoring(",
        '@app.get("/phase16/monitoring")',
        '@app.get("/phase15/health")',
        "initialize_production_runtime()",
        "perform_startup_rollover_if_requested",
        "send_heartbeat()",
        "production_shutdown_requested()",
        "production_shutdown_wait(",
    )
    for item in required:
        assert item in source

    rollover = source.index("perform_startup_rollover_if_requested")
    phase15 = source.index("initialize_production_runtime()", source.index('if __name__ == "__main__":'))
    phase16 = source.index("initialize_phase16_monitoring(", source.index('if __name__ == "__main__":'))
    scanner = source.index("scanner_thread.start()")
    assert rollover < phase15 < phase16 < scanner