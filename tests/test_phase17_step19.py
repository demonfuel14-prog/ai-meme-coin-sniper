from pathlib import Path


def test_phase17_runtime_security_integration_preserves_previous_phases():
    source = Path(
        "run_bot.py"
    ).read_text(
        encoding="utf-8-sig"
    )

    required = (
        "from python.phase17_security import (",
        "initialize_phase17_security()",
        "apply_security_headers(response)",
        "public_phase16_status(",
        '@app.get("/phase17/security")',
        '@app.get("/phase16/monitoring")',
        '@app.get("/phase15/health")',
        "initialize_phase16_monitoring(",
        "initialize_production_runtime()",
        "perform_startup_rollover_if_requested",
        "phase16_startup_failure(",
        "scanner_thread.start()",
    )

    for item in required:
        assert item in source

    main = source.index(
        'if __name__ == "__main__":'
    )

    phase15 = source.index(
        "initialize_production_runtime()",
        main,
    )

    phase16 = source.index(
        "initialize_phase16_monitoring(",
        main,
    )

    phase17 = source.index(
        "initialize_phase17_security()",
        main,
    )

    rollover = source.index(
        "perform_startup_rollover_if_requested",
        main,
    )

    scanner = source.index(
        "scanner_thread.start()",
        main,
    )

    # Preserve the startup order already accepted and frozen in
    # Phase 16. Phase 17 adds its security gate after the existing
    # Phase 15/16 hardening and before rollover/hydration + scanner.
    assert (
        phase15
        < phase16
        < phase17
        < rollover
        < scanner
    )