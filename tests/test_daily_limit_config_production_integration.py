from pathlib import Path

from python.production_paper_fresh_epoch import (
    DAILY_LIMIT_CONFIG_FILENAME,
    DAILY_LIMIT_STATE_FILENAME,
    PRESERVE_IN_PLACE_FILES,
    STAGED_REPLACEMENT_FILES,
)


def test_daily_limit_config_filename_is_stable():
    assert DAILY_LIMIT_CONFIG_FILENAME == (
        "daily_limit_config.json"
    )


def test_user_daily_limit_config_survives_fresh_epoch():
    assert DAILY_LIMIT_CONFIG_FILENAME in (
        PRESERVE_IN_PLACE_FILES
    )

    assert DAILY_LIMIT_CONFIG_FILENAME not in (
        STAGED_REPLACEMENT_FILES
    )


def test_daily_notification_state_still_resets_per_epoch():
    assert DAILY_LIMIT_STATE_FILENAME == (
        "daily_limit_state.json"
    )

    assert DAILY_LIMIT_STATE_FILENAME in (
        STAGED_REPLACEMENT_FILES
    )

    assert DAILY_LIMIT_STATE_FILENAME not in (
        PRESERVE_IN_PLACE_FILES
    )


def test_config_and_notification_state_are_separate():
    assert DAILY_LIMIT_CONFIG_FILENAME != (
        DAILY_LIMIT_STATE_FILENAME
    )


def test_production_preflight_recognizes_runtime_config():
    source = Path(
        "python/production_preflight.py"
    ).read_text(
        encoding="utf-8"
    )

    assert (
        '"daily_limit_config.json": dict'
        in source
    )


def test_dashboard_daily_limit_post_uses_shared_password_verifier():
    source = Path(
        "dashboard.py"
    ).read_text(
        encoding="utf-8"
    )

    route_start = source.index(
        '@app.route(\n'
        '    "/api/daily-limits",'
    )

    route_end = source.index(
        '@app.route("/api/phase21-research")',
        route_start,
    )

    route = source[
        route_start:route_end
    ]

    assert (
        "verify_control_password("
        in route
    )

    assert (
        'data.get("password")'
        in route
    )

    assert (
        '!= CONTROL_PASSWORD'
        not in route
    )


def test_daily_limit_dashboard_remains_simulation_only():
    source = Path(
        "dashboard.py"
    ).read_text(
        encoding="utf-8"
    )

    route_start = source.index(
        '@app.route(\n'
        '    "/api/daily-limits",'
    )

    route_end = source.index(
        '@app.route("/api/phase21-research")',
        route_start,
    )

    route = source[
        route_start:route_end
    ]

    assert (
        '"simulation_only": True'
        in route
    )
