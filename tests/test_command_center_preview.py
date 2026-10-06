from pathlib import Path
from command_center_preview import app

PAGE = Path("command_center/index.html").read_text(encoding="utf-8")
CSS = Path("command_center/assets/command-center.css").read_text(encoding="utf-8")
JS = Path("command_center/assets/command-center.js").read_text(encoding="utf-8")

def test_coded_command_center_contract():
    assert "/command-center/assets/command-center.css" in PAGE
    assert "/command-center/assets/command-center.js" in PAGE
    assert "storyboard.jpg" not in PAGE
    assert "strategy-hq.jpg" not in PAGE
    assert "background-image:url" not in CSS
    assert 'id="campus"' in PAGE
    assert "overflow:hidden" in CSS
    assert "1920px" in CSS and "1080px" in CSS

def test_campus_is_building_navigation_not_tabs():
    for room in ("command","market","trading","strategy","research","risk","vault"):
        assert f'data-nav="{room}"' in PAGE
        assert f'id="{room}"' in PAGE
    for name in ("COMMAND CENTER","MARKET RADAR","LIVE TRADING FLOOR","STRATEGY HQ","AI RESEARCH LAB","RISK &amp; SECURITY CENTER","PERFORMANCE VAULT"):
        assert name in PAGE
    assert "facility-label" in PAGE
    assert "room-nav" in PAGE

def test_quality_and_animation_are_lightweight():
    for token in ("@keyframes pulse","@keyframes float","@keyframes spin","@keyframes radar","prefers-reduced-motion"):
        assert token in CSS
    assert "canvas" not in PAGE.lower()
    assert "webgl" not in PAGE.lower()
    assert "setInterval" in JS
    assert "document.hidden" in JS
    assert "10000" in JS

def test_strategy_hq_is_fully_coded_and_dynamic():
    for token in (
        'id="candidate-deck"',
        'id="leaderboard-body"',
        'id="selected-strategy"',
        'id="promote-btn"',
        "CURRENT ACTIVE STRATEGY",
        "STRATEGY HQ STATUS",
        "SEARCH &amp; EVOLUTION",
        "TOP 5 STRATEGY LEADERBOARD",
        "PROMOTE TO LIVE STRATEGY",
    ):
        assert token in PAGE
    assert 'api("/api/foundry/strategy-hq")' in JS
    assert "renderHQ" in JS
    assert "leaderboard_metrics" in JS
    assert "QUALIFIED" in JS

def test_all_room_data_sources_are_live_linked():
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
    ):
        assert endpoint in JS

def test_preview_server_and_static_files():
    client=app.test_client()
    assert client.get("/").status_code==200
    css=client.get("/command-center/assets/command-center.css")
    js=client.get("/command-center/assets/command-center.js")
    assert css.status_code==200 and b".facility" in css.data
    assert js.status_code==200 and b"renderHQ" in js.data
    h=client.get("/health").get_json()
    assert h["simulation_only"] is True

def test_top5_have_real_preview_metrics_and_no_zero_score():
    client=app.test_client()
    hq=client.get("/api/foundry/strategy-hq").get_json()
    assert len(hq["top_candidates"])==5
    for candidate in hq["top_candidates"]:
        m=candidate["leaderboard_metrics"]
        assert m["executed_trades"]>0
        assert m["win_rate_pct"]>0
        assert m["fees_paid_usd"]>0
        assert m["profit_factor"]>0
        assert candidate["score"]>0
    assert hq["automatic_champion_switching"] is False

def test_promotion_stays_read_only_in_preview():
    assert 'fetch("/api/foundry/activate"' not in JS
    assert 'fetch("/api/foundry/rollback"' not in JS
    assert 'fetch("/phase23/evolution/promote"' not in JS
    assert "password + explicit confirmation" in JS
    client=app.test_client()
    champion=client.get("/api/champion-status").get_json()
    assert champion["safety"]["automatic_champion_promotion_allowed"] is False
    assert champion["safety"]["real_money_execution_allowed"] is False

def test_navigation_and_escape():
    assert 'history.replaceState' in JS
    assert 'location.hash.slice(1)' in JS
    assert 'e.key==="Escape"' in JS
