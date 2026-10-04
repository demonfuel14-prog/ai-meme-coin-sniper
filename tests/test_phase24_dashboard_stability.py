from __future__ import annotations

import re
import threading
import time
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


def wait_for_refresh(provider):
    deadline = time.monotonic() + 5.0

    while (
        provider._phase24_cache_state[
            "refreshing"
        ]
        and time.monotonic() < deadline
    ):
        time.sleep(0.01)

    assert (
        provider._phase24_cache_state[
            "refreshing"
        ]
        is False
    )


def test_all_phase24_routes_are_cached():
    assert (
        DASHBOARD_SOURCE.count(
            "@_phase24_cached_route()"
        )
        == 10
    )

    for route in PHASE24_ROUTES:
        route_marker = (
            '@app.route("'
            + route
            + '")'
        )

        start = DASHBOARD_SOURCE.index(
            route_marker
        )

        window = DASHBOARD_SOURCE[
            start:start + 260
        ]

        assert (
            "@_phase24_cached_route()"
            in window
        )


def test_v2_cache_contract():
    markers = (
        "PHASE24_STALE_WHILE_REVALIDATE_V2",
        "_PHASE24_DASHBOARD_CACHE_TTL_SECONDS = 180.0",
        "_PHASE24_DASHBOARD_REFRESH_WORKERS = 2",
        "ThreadPoolExecutor",
        "X-Phase24-Cache",
        '"HIT"',
        '"MISS"',
        '"STALE"',
    )

    for marker in markers:
        assert marker in DASHBOARD_SOURCE


def test_browser_refresh_is_sequential():
    start = DASHBOARD_SOURCE.index(
        "PHASE24_DASHBOARD_SINGLE_FLIGHT_BEGIN"
    )

    end = DASHBOARD_SOURCE.index(
        "PHASE24_DASHBOARD_SINGLE_FLIGHT_END"
    )

    section = DASHBOARD_SOURCE[
        start:end
    ]

    markers = (
        "PHASE24_SEQUENTIAL_REFRESH_V2",
        "phase24ProfitabilityRefreshPromise",
        "runPhase24ProfitabilityResearchRefresh",
        "for (const call of calls)",
        "const value = await call()",
        "document.visibilityState",
    )

    for marker in markers:
        assert marker in section

    assert "Promise.allSettled" not in section

    assert (
        "refreshPhase24ProfitabilityResearch, 60000"
        in DASHBOARD_SOURCE
    )

    assert (
        "refreshPhase24ProfitabilityResearch, 30000"
        not in DASHBOARD_SOURCE
    )


def test_fresh_cache_reuses_snapshot():
    calls = {"count": 0}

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
        "/cache-hit-test"
    ):
        first = provider()
        second = provider()

    assert calls["count"] == 1

    assert first.status_code == 200
    assert second.status_code == 200

    assert (
        first.headers[
            "X-Phase24-Cache"
        ]
        == "MISS"
    )

    assert (
        second.headers[
            "X-Phase24-Cache"
        ]
        == "HIT"
    )


def test_expired_snapshot_returns_without_waiting():
    calls = {"count": 0}

    refresh_started = threading.Event()
    release_refresh = threading.Event()

    @dashboard._phase24_cached_route(
        ttl_seconds=0.01
    )
    def provider():
        calls["count"] += 1

        if calls["count"] >= 2:
            refresh_started.set()

            release_refresh.wait(
                timeout=5.0
            )

        return {
            "ok": True,
            "count": calls["count"],
        }

    with dashboard.app.test_request_context(
        "/stale-test"
    ):
        first = provider()

    assert first.status_code == 200

    time.sleep(0.03)

    started = time.perf_counter()

    with dashboard.app.test_request_context(
        "/stale-test"
    ):
        stale = provider()

    elapsed = (
        time.perf_counter()
        - started
    )

    assert stale.status_code == 200

    assert (
        stale.headers[
            "X-Phase24-Cache"
        ]
        == "STALE"
    )

    assert elapsed < 0.5

    assert refresh_started.wait(
        timeout=2.0
    )

    release_refresh.set()

    wait_for_refresh(
        provider
    )


def test_expired_snapshot_is_single_flight():
    calls = {"count": 0}

    refresh_started = threading.Event()
    release_refresh = threading.Event()

    @dashboard._phase24_cached_route(
        ttl_seconds=0.01
    )
    def provider():
        calls["count"] += 1

        if calls["count"] >= 2:
            refresh_started.set()

            release_refresh.wait(
                timeout=5.0
            )

        return {
            "ok": True,
            "count": calls["count"],
        }

    with dashboard.app.test_request_context(
        "/single-flight-test"
    ):
        provider()

    time.sleep(0.03)

    responses = []

    for _ in range(10):
        with dashboard.app.test_request_context(
            "/single-flight-test"
        ):
            responses.append(
                provider()
            )

    assert all(
        response.status_code == 200
        for response in responses
    )

    assert all(
        response.headers[
            "X-Phase24-Cache"
        ]
        == "STALE"
        for response in responses
    )

    assert refresh_started.wait(
        timeout=2.0
    )

    # One cold calculation + one refresh.
    assert calls["count"] == 2

    release_refresh.set()

    wait_for_refresh(
        provider
    )


def test_failed_refresh_keeps_last_good_snapshot():
    calls = {"count": 0}

    @dashboard._phase24_cached_route(
        ttl_seconds=0.01
    )
    def provider():
        calls["count"] += 1

        if calls["count"] >= 2:
            raise RuntimeError(
                "synthetic refresh failure"
            )

        return {
            "ok": True,
            "generation": 1,
        }

    with dashboard.app.test_request_context(
        "/refresh-failure-test"
    ):
        first = provider()

    assert first.status_code == 200

    time.sleep(0.03)

    with dashboard.app.test_request_context(
        "/refresh-failure-test"
    ):
        stale = provider()

    assert stale.status_code == 200

    assert stale.get_json() == {
        "ok": True,
        "generation": 1,
    }

    wait_for_refresh(
        provider
    )

    assert (
        provider._phase24_cache_state[
            "response"
        ]
        is not None
    )

    assert (
        provider._phase24_cache_state[
            "last_refresh_error"
        ]
        is not None
    )


def test_waitress_configuration_not_increased():
    assert (
        "PHASE24_WAITRESS_STABILITY_BEGIN"
        in RUN_BOT_SOURCE
    )

    assert "WAITRESS_THREADS" in RUN_BOT_SOURCE

    assert (
        "WAITRESS_CONNECTION_LIMIT"
        in RUN_BOT_SOURCE
    )

    threads = re.search(
        r'WAITRESS_THREADS"\s*,\s*"8"',
        RUN_BOT_SOURCE,
        re.DOTALL,
    )

    connections = re.search(
        r'WAITRESS_CONNECTION_LIMIT"\s*,\s*"100"',
        RUN_BOT_SOURCE,
        re.DOTALL,
    )

    assert threads is not None
    assert connections is not None


def test_cache_layer_has_no_production_authority():
    start = DASHBOARD_SOURCE.index(
        "PHASE24_DASHBOARD_STABILITY_BEGIN"
    )

    end = DASHBOARD_SOURCE.index(
        "PHASE24_DASHBOARD_STABILITY_END"
    )

    cache_source = DASHBOARD_SOURCE[
        start:end
    ].lower()

    forbidden = (
        "papertrader(",
        "promote_top5_strategy(",
        "execute_trade(",
        "private_key",
        "wallet_sign",
    )

    for marker in forbidden:
        assert marker not in cache_source


def test_strategy_hq_browser_polling_is_single_flight_and_visibility_aware():
    markers = (
        "foundryStrategyHQRefreshPromise",
        "async function updateFoundryStrategyHQOnce()",
        "if (foundryStrategyHQRefreshPromise)",
        'document.visibilityState === "visible"',
        "}, 30000);",
    )
    for marker in markers:
        assert marker in DASHBOARD_SOURCE

    assert (
        "setInterval(() => updateFoundryStrategyHQ().catch(console.error), 15000);"
        not in DASHBOARD_SOURCE
    )
