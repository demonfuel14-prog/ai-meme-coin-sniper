from pathlib import Path


def test_phase15_runtime_wiring_and_rollover_retirement():
    run_bot = Path(
        "run_bot.py"
    ).read_text(
        encoding="utf-8-sig"
    )

    assert (
        "initialize_production_runtime()"
        in run_bot
    )

    assert (
        '@app.get("/phase15/health")'
        in run_bot
    )

    assert (
        "production_shutdown_requested()"
        in run_bot
    )

    assert (
        "production_shutdown_wait("
        in run_bot
    )

    # The startup helper remains so the already-active
    # production epoch can hydrate its validation namespace.
    assert (
        "perform_startup_rollover_if_requested"
        in run_bot
    )

    # The one-time command/request itself is retired.
    assert not Path(
        "production_paper_rollover_request.json"
    ).exists()


def test_dashboard_phase15_consistency_fixes_present():
    dashboard = Path(
        "dashboard.py"
    ).read_text(
        encoding="utf-8-sig"
    )

    assert (
        "const formatWinRate = (value) =>"
        in dashboard
    )

    assert (
        "formatWinRate(\n"
        "                champion.win_rate"
        in dashboard
    )

    assert (
        "formatWinRate(\n"
        "                challenger.win_rate"
        in dashboard
    )

    assert (
        '"COMPATIBILITY DEFAULTS"'
        in dashboard
    )