from pathlib import Path

import dashboard


ROOT = Path(__file__).resolve().parents[1]

DASHBOARD_SOURCE = (
    ROOT / "dashboard.py"
).read_text(
    encoding="utf-8-sig"
)

RUN_BOT_SOURCE = (
    ROOT / "run_bot.py"
).read_text(
    encoding="utf-8-sig"
)


PHASE24_ROUTES = (
    "/api/multi-timeframe-momentum",
    "/api/liquidity-quality",
    "/api/entry-confirmation",
    "/api/market-regime-intelligence",
    "/api/token-risk-intelligence",
    "/api/adaptive-exit-research",
    "/api/setup-specific-position-sizing",
    "/api/trade-quality-learning",
    "/api/walk-forward-overfitting",
    "/api/profitability-first-evolution",
)


def test_all_phase24_routes_are_server_cached():
    assert (
        DASHBOARD_SOURCE.count(
            "@_phase24_cached_route()"
        )
        == len(PHASE24_ROUTES)
    )

    for route in PHASE24_ROUTES:
        marker = f'@app.route("{route}")'

        start = DASHBOARD_SOURCE.index(
            marker
        )

        window = DASHBOARD_SOURCE[
            start:start + 220
        ]

        assert (
            "@_phase24_cached_route()"
            in window
        )


def test_phase24_master_refresh_is_single_flight():
    assert (
        "PHASE24_DASHBOARD_SINGLE_FLIGHT_BEGIN"
        in DASHBOARD_SOURCE
    )

    assert (
        "phase24ProfitabilityRefreshPromise"
        in DASHBOARD_SOURCE
    )

    assert (
        'document.visibilityState !== "visible"'
        in DASHBOARD_SOURCE
    )

    assert (
        "Promise.allSettled"
        in DASHBOARD_SOURCE
    )

    assert (
        "setInterval("
        "refreshPhase24ProfitabilityResearch, "
        "60000"
        ");"
        in DASHBOARD_SOURCE
    )

    assert (
        "setInterval("
        "refreshPhase24ProfitabilityResearch, "
        "30000"
        ");"
        not in DASHBOARD_SOURCE
    )


def test_phase24_cache_reuses_successful_response():
    calls = {
        "count": 0,
    }

    @dashboard._phase24_cached_route(
        ttl_seconds=60.0
    )
    def provider():
        calls["count"] += 1

        return {
            "ok": True,
            "count": calls["count"],
        }

    with dashboard.app.test_request_context(
        "/phase24-cache-test"
    ):
        first = provider()
        second = provider()

    assert calls["count"] == 1

    assert first.status_code == 200
    assert second.status_code == 200

    assert first.get_json() == {
        "ok": True,
        "count": 1,
    }

    assert second.get_json() == {
        "ok": True,
        "count": 1,
    }


def test_phase24_cache_does_not_cache_errors():
    calls = {
        "count": 0,
    }

    @dashboard._phase24_cached_route(
        ttl_seconds=60.0
    )
    def provider():
        calls["count"] += 1

        return {
            "ok": False,
        }, 503

    with dashboard.app.test_request_context(
        "/phase24-cache-error-test"
    ):
        first = provider()
        second = provider()

    assert first.status_code == 503
    assert second.status_code == 503

    assert calls["count"] == 2


def test_waitress_has_bounded_stability_settings():
    assert (
        '"WAITRESS_THREADS",'
        in RUN_BOT_SOURCE
    )

    assert (
        '"8",'
        in RUN_BOT_SOURCE
    )

    assert (
        '"WAITRESS_CONNECTION_LIMIT",'
        in RUN_BOT_SOURCE
    )

    assert (
        '"WAITRESS_CLEANUP_INTERVAL",'
        in RUN_BOT_SOURCE
    )

    assert (
        '"WAITRESS_CHANNEL_TIMEOUT",'
        in RUN_BOT_SOURCE
    )

    # We intentionally did not solve this by
    # massively increasing the connection limit.
    assert (
        '"WAITRESS_CONNECTION_LIMIT",\n'
        '                    "200"'
        not in RUN_BOT_SOURCE
    )
