from pathlib import Path
import re

import command_center_preview as preview
from command_center_preview import app

PAGE = Path("command_center/index.html").read_text(encoding="utf-8")
CSS = Path("command_center/assets/command-center.css").read_text(encoding="utf-8")
JS = Path("command_center/assets/command-center.js").read_text(encoding="utf-8")


def test_coded_command_center_contract():
    assert "/command-center/assets/command-center.css" in PAGE
    assert "/command-center/assets/command-center.js" in PAGE
    for asset in ("storyboard.jpg", "strategy-hq.jpg", ".png", ".webp"):
        assert asset not in PAGE.lower()
    assert "background-image:url" not in CSS
    assert 'id="campus"' in PAGE
    assert "overflow:hidden" in CSS
    assert "1920px" in CSS and "1080px" in CSS


def test_campus_is_building_navigation_not_tabs():
    for room in ("command", "market", "trading", "strategy", "research", "risk", "vault"):
        assert f'data-nav="{room}"' in PAGE
        assert f'id="{room}"' in PAGE
    for name in (
        "COMMAND CENTER", "MARKET RADAR", "LIVE TRADING FLOOR",
        "STRATEGY HQ", "AI RESEARCH LAB",
        "RISK &amp; SECURITY CENTER", "PERFORMANCE VAULT",
    ):
        assert name in PAGE
    assert "facility-label" in PAGE
    assert "room-nav" in PAGE


def test_quality_and_animation_are_lightweight():
    for token in (
        "@keyframes pulse", "@keyframes float", "@keyframes spin",
        "@keyframes radar", "@keyframes waterShimmer",
        "prefers-reduced-motion",
    ):
        assert token in CSS
    assert "canvas" not in PAGE.lower()
    assert "webgl" not in PAGE.lower()
    assert "<video" not in PAGE.lower()
    assert "setInterval" in JS
    assert "document.hidden" in JS
    assert "10000" in JS


def test_strategy_hq_matches_dynamic_reference_contract():
    for token in (
        'id="candidate-deck"',
        'id="leaderboard-body"',
        'id="selected-strategy"',
        'id="promote-btn"',
        'id="rollback-champion-btn"',
        "CURRENT ACTIVE STRATEGY",
        "STRATEGY HQ STATUS",
        "SEARCH &amp; EVOLUTION",
        "TOP 5 STRATEGY LEADERBOARD",
        "PROMOTE TO LIVE STRATEGY",
        "ROLLBACK CHAMPION",
    ):
        assert token in PAGE
    assert 'api("/api/foundry/strategy-hq")' in JS
    assert "renderHQ" in JS
    assert "leaderboard_metrics" in JS
    assert "QUALIFIED" in JS
    for heading in (
        "Version", "Max DD", "Avg Trade", "Realized PnL",
        "Profit Factor", "Progress",
    ):
        assert heading in PAGE


def test_old_dashboard_control_fundamentals_are_present():
    for token in (
        'id="runtime-state"',
        'id="emergency-stop-btn"',
        'id="resume-trading-btn"',
        'id="daily-tp-input"',
        'id="daily-sl-input"',
        'id="save-daily-limits-btn"',
        'id="control-password-input"',
        'id="control-confirm-input"',
    ):
        assert token in PAGE
    for endpoint in (
        "/api/control-status",
        "/api/daily-limits",
        "/api/emergency-stop/status",
        "/api/emergency-stop/activate",
        "/api/emergency-stop/resume",
        "/api/foundry/activate",
        "/api/foundry/rollback",
    ):
        assert endpoint in JS
    assert "USE THIS STRATEGY" in JS
    assert 'phrase:"ROLLBACK"' in JS


def test_all_room_data_sources_are_linked():
    for endpoint in (
        "/api/data",
        "/api/execution-metrics",
        "/api/champion-status",
        "/api/foundry/strategy-hq",
        "/api/multi-timeframe-momentum",
        "/api/liquidity-quality",
        "/api/market-regime-intelligence",
        "/api/token-risk-intelligence",
        "/api/phase21-research",
        "/api/walk-forward-overfitting",
        "/api/experiment-database",
        "/api/emergency-stop/status",
        "/api/historical-data",
        "/api/daily-limits",
        "/api/control-status",
    ):
        assert endpoint in JS


def test_preview_server_static_files_and_source_identity():
    client = app.test_client()
    assert client.get("/").status_code == 200
    css = client.get("/command-center/assets/command-center.css")
    js = client.get("/command-center/assets/command-center.js")
    assert css.status_code == 200 and b".facility" in css.data
    assert js.status_code == 200 and b"renderHQ" in js.data
    health = client.get("/health").get_json()
    assert health["simulation_only"] is True
    assert health["data_source"] in {"railway_history", "persistent_volume"}


def test_railway_history_fallback_uses_recovered_runtime_not_old_fake_mock():
    if preview.AUTHORITATIVE_DATA:
        return
    client = app.test_client()
    data = client.get("/api/data").get_json()
    portfolio = data["portfolio"]
    assert portfolio["starting_balance"] == 1000.0
    assert portfolio["virtual_balance"] == 97.47
    assert portfolio["realized_pnl_usd"] == -902.48
    assert portfolio["closed_trade_count"] == 111
    assert portfolio["win_rate_pct"] == 54.05
    assert data["data_source"] == "railway_history"

    champion = client.get("/api/champion-status").get_json()
    assert champion["champion"]["champion_version"] == "strategy_16"

    daily = client.get("/api/daily-limits").get_json()
    assert daily["daily_pnl"] == -211.80
    assert daily["active_limit"] == "stop_loss"


def test_railway_foundry_top5_matches_last_known_runtime_history():
    if preview.AUTHORITATIVE_DATA:
        return
    client = app.test_client()
    hq = client.get("/api/foundry/strategy-hq").get_json()
    assert hq["cycle_count"] == 342
    assert len(hq["top_candidates"]) == 5
    assert [row["strategy_id"] for row in hq["top_candidates"]] == [
        "candidate_g000007_breakout_0001_f29e14c52754",
        "candidate_g000007_liquidity_0000_919c74be8a1e",
        "candidate_g000007_regime_adaptive_0000_e2abcd22309a",
        "candidate_g000007_momentum_0000_44d0f1821ae7",
        "candidate_g000006_dynamic_sizing_0000_debe59d97e63",
    ]
    for candidate in hq["top_candidates"]:
        metrics = candidate["leaderboard_metrics"]
        assert metrics["executed_trades"] > 0
        assert metrics["win_rate_pct"] > 0
        assert metrics["realized_pnl_usd"] > 0
        assert metrics["profit_factor"] > 0
        assert candidate["status"] == "VALIDATION"
    assert hq["automatic_champion_switching"] is False


def _with_test_password():
    app.config["CONTROL_PASSWORD_OVERRIDE"] = "command-center-test-password"


def _clear_test_password():
    app.config.pop("CONTROL_PASSWORD_OVERRIDE", None)


def test_control_password_is_required_and_never_exposed():
    client = app.test_client()
    _with_test_password()
    try:
        status = client.get("/api/control-status").get_json()
        assert status["password_configured"] is True
        encoded = str(status)
        assert "command-center-test-password" not in encoded

        for path, payload in (
            ("/api/emergency-stop/activate", {}),
            ("/api/emergency-stop/resume", {}),
            ("/api/daily-limits", {"take_profit": 100, "stop_loss": -50}),
            ("/api/foundry/activate", {
                "strategy_id": "candidate_g000007_breakout_0001_f29e14c52754",
                "confirmation": "USE THIS STRATEGY",
            }),
            ("/api/foundry/rollback", {"confirmation": "ROLLBACK"}),
        ):
            response = client.post(path, json=payload)
            assert response.status_code == 401
            assert response.get_json()["error"] == "Unauthorized"
    finally:
        _clear_test_password()


def test_daily_limits_preserve_password_validation_and_sign_contract():
    client = app.test_client()
    _with_test_password()
    old_limits = preview._preview_limits
    try:
        bad_tp = client.post("/api/daily-limits", json={
            "password": "command-center-test-password",
            "take_profit": 0,
            "stop_loss": -50,
        })
        assert bad_tp.status_code == 400

        bad_sl = client.post("/api/daily-limits", json={
            "password": "command-center-test-password",
            "take_profit": 100,
            "stop_loss": 50,
        })
        assert bad_sl.status_code == 400

        if not preview.AUTHORITATIVE_DATA:
            saved = client.post("/api/daily-limits", json={
                "password": "command-center-test-password",
                "take_profit": 250,
                "stop_loss": -125,
            })
            assert saved.status_code == 200
            body = saved.get_json()
            assert body["take_profit"] == 250
            assert body["stop_loss"] == -125
    finally:
        preview._preview_limits = old_limits
        _clear_test_password()


def test_emergency_stop_and_resume_preserve_password_gate():
    if preview.AUTHORITATIVE_DATA:
        return
    client = app.test_client()
    _with_test_password()
    old_state = preview._preview_emergency
    try:
        stopped = client.post("/api/emergency-stop/activate", json={
            "password": "command-center-test-password",
        })
        assert stopped.status_code == 200
        assert stopped.get_json()["emergency_stop"] is True
        assert client.get("/api/control-status").get_json()["state"] == "EMERGENCY_STOPPED"

        resumed = client.post("/api/emergency-stop/resume", json={
            "password": "command-center-test-password",
        })
        assert resumed.status_code == 200
        assert resumed.get_json()["emergency_stop"] is False
        # Railway history still records the daily stop-loss hit.
        assert client.get("/api/control-status").get_json()["state"] == "DAILY_STOP_LOSS_HIT"
    finally:
        preview._preview_emergency = old_state
        _clear_test_password()


def test_strategy_promotion_is_qualified_only_and_exactly_confirmed():
    if preview.AUTHORITATIVE_DATA:
        return
    client = app.test_client()
    _with_test_password()
    try:
        candidate = "candidate_g000007_breakout_0001_f29e14c52754"
        wrong_phrase = client.post("/api/foundry/activate", json={
            "password": "command-center-test-password",
            "strategy_id": candidate,
            "confirmation": "PROMOTE",
        })
        assert wrong_phrase.status_code == 400
        assert "USE THIS STRATEGY" in wrong_phrase.get_json()["error"]

        not_qualified = client.post("/api/foundry/activate", json={
            "password": "command-center-test-password",
            "strategy_id": candidate,
            "confirmation": "USE THIS STRATEGY",
        })
        assert not_qualified.status_code == 400
        assert "QUALIFIED" in not_qualified.get_json()["error"]
    finally:
        _clear_test_password()


def test_champion_rollback_requires_exact_confirmation():
    client = app.test_client()
    _with_test_password()
    try:
        wrong = client.post("/api/foundry/rollback", json={
            "password": "command-center-test-password",
            "confirmation": "YES",
        })
        assert wrong.status_code == 400
        assert "ROLLBACK" in wrong.get_json()["error"]
    finally:
        _clear_test_password()


def test_safety_contract_remains_manual_and_simulation_only():
    client = app.test_client()
    champion = client.get("/api/champion-status").get_json()
    safety = champion["safety"]
    assert safety["automatic_champion_promotion_allowed"] is False
    assert safety["real_money_execution_allowed"] is False
    if "unattended_promotion_allowed" in safety:
        assert safety["unattended_promotion_allowed"] is False
    if "automatic_rollback_allowed" in safety:
        assert safety["automatic_rollback_allowed"] is False


def test_production_schema_adapters_are_present():
    assert "Array.isArray(portfolio.open_positions)" in JS
    assert "portfolio.closed_trades" in JS
    assert "realizedFromTrades" in JS
    assert "unrealizedFromPositions" in JS
    assert "market_summary.bullish" in JS
    assert "current.current_regime" in JS
    assert "emergency?.emergency_stop" in JS
    assert "qualification.score" in JS
    assert "qualification_metrics.max_drawdown_pct" in JS


def test_every_visible_dynamic_surface_has_renderer():
    for token in (
        'id="opportunity-list"', 'id="activity-list"', 'id="mutation-list"',
        'id="trade-pod-1-symbol"', 'id="trade-pod-2-symbol"',
        'id="risk-max-exposure"', 'id="risk-daily"', 'id="risk-maxdd"',
        'id="vault-best"', 'id="vault-worst"',
        'id="runtime-state"', 'id="daily-limit-runtime"',
    ):
        assert token in PAGE
    for renderer in (
        "renderOpportunities", "renderPositions", "renderActivity",
        "renderMutations", "updateRisk", "updateVault",
        "updateDailyControls", "updateControlStatus",
    ):
        assert renderer in JS


def test_navigation_escape_and_dom_integrity():
    assert "history.replaceState" in JS
    assert "location.hash.slice(1)" in JS
    assert 'e.key==="Escape"' in JS

    ids = re.findall(r'id="([^"]+)"', PAGE)
    assert len(ids) == len(set(ids)), "Duplicate DOM id in Command Center"
    id_set = set(ids)

    literal_targets = set(re.findall(r'\$\("([A-Za-z0-9_-]+)"\)', JS))
    missing = sorted(x for x in literal_targets if x not in id_set)
    assert not missing, f"JavaScript targets missing from DOM: {missing}"

    nav_targets = set(re.findall(r'data-nav="([^"]+)"', PAGE))
    assert nav_targets <= id_set


def test_performance_vault_equity_is_live_not_baked():
    assert 'id="equity-line"' in PAGE
    assert 'id="equity-area"' in PAGE
    assert "equitySeries" in JS
    assert "renderEquity" in JS
    assert "closed_trades" in JS


def test_no_secret_value_is_baked_into_frontend():
    forbidden = (
        "CONTROL_PASSWORD=", "DISCORD_WEBHOOK_URL=", "PRIVATE KEY",
        "BEGIN OPENSSH", "BEGIN RSA",
    )
    for value in forbidden:
        assert value not in PAGE
        assert value not in JS


def test_final_campus_is_full_bleed_coded_vector_scene():
    assert 'class="campus-scene"' in PAGE
    assert '<svg class="campus-scene"' in PAGE
    assert 'preserveAspectRatio="xMidYMid slice"' in PAGE
    assert 'class="svg-facility svg-command"' in PAGE
    assert 'class="svg-facility svg-market"' in PAGE
    assert 'class="svg-facility svg-trading"' in PAGE
    assert 'class="svg-facility svg-strategy"' in PAGE
    assert 'class="svg-facility svg-research"' in PAGE
    assert 'class="svg-facility svg-risk"' in PAGE
    assert 'class="svg-facility svg-vault"' in PAGE
    assert PAGE.count('class="campus-hotspot') == 7
    assert "Math.min(window.innerWidth/W,window.innerHeight/H)" in JS
    assert "scenic bleed, never black letterboxing" in JS
    assert "#app:before" in CSS
    assert "#app:after" in CSS
    assert ".campus-scene" in CSS
    assert ".campus-hotspot" in CSS

def test_final_campus_uses_no_reference_raster_artwork():
    campus = PAGE.split('<section id="campus"',1)[1].split('<section id="command"',1)[0]
    for ext in (".jpg", ".jpeg", ".png", ".webp", "storyboard", "strategy-hq"):
        assert ext not in campus.lower()
    assert "<image" not in campus.lower()


def test_campus_reference_detail_and_safe_framing():
    campus = PAGE.split('<section id="campus"',1)[1].split('<section id="command"',1)[0]
    for token in (
        'id="facadeRibs"', 'id="warmFacade"', 'id="surfaceTexture"',
        'auxiliary campus architecture', 'foreground entry bridge + wall',
        'distant mountain range', 'waterfalls', 'campus roads',
        'class="svg-facility svg-command"', 'class="svg-facility svg-market"',
        'class="svg-facility svg-trading"', 'class="svg-facility svg-strategy"',
        'class="svg-facility svg-research"', 'class="svg-facility svg-risk"',
        'class="svg-facility svg-vault"',
    ):
        assert token in campus
    assert "overflow:hidden" in CSS
    assert "Math.min(window.innerWidth/W,window.innerHeight/H)" in JS
