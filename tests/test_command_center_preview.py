from pathlib import Path
import re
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
        "/api/daily-limits",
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


def test_every_visible_dynamic_surface_has_live_renderer():
    for token in (
        'id="opportunity-list"',
        'id="activity-list"',
        'id="mutation-list"',
        'id="trade-pod-1-symbol"',
        'id="trade-pod-2-symbol"',
        'id="risk-max-exposure"',
        'id="risk-daily"',
        'id="risk-maxdd"',
        'id="vault-best"',
        'id="vault-worst"',
    ):
        assert token in PAGE
    for renderer in ("renderOpportunities","renderPositions","renderActivity","renderMutations","updateRisk","updateVault"):
        assert renderer in JS

def test_preview_supplies_dynamic_room_telemetry():
    client=app.test_client()
    data=client.get("/api/data").get_json()
    assert len(data["portfolio"]["open_positions"]) >= 2
    assert len(data["market"]["top_opportunities"]) >= 4
    assert len(data["recent_activity"]) >= 4
    assert data["risk"]["max_exposure_pct"] > 0
    execution=client.get("/api/execution-metrics").get_json()
    for key in ("today_trades","best_trade_usd","worst_trade_usd","max_drawdown_pct"):
        assert key in execution
    research=client.get("/api/phase21-research").get_json()
    assert research["experiments"]["entry_timing"] > 0
    assert len(research["recent_mutations"]) >= 4
    daily=client.get("/api/daily-limits").get_json()
    assert daily["simulation_only"] is True
    assert "daily_pnl" in daily

def test_no_baked_reference_images_or_mutating_requests():
    assert ".png" not in PAGE.lower()
    assert ".jpg" not in PAGE.lower()
    assert ".webp" not in PAGE.lower()
    for endpoint in (
        "/api/foundry/activate",
        "/api/foundry/rollback",
        "/phase23/evolution/promote",
        "/api/emergency-stop/activate",
        "/api/emergency-stop/resume",
    ):
        assert f'fetch("{endpoint}"' not in JS


def test_production_schema_adapters_are_present():
    # Current production paper history stores open_positions as an array and
    # execution metrics do not own strategy profitability. The frontend must
    # derive trading performance safely from paper history when needed.
    assert "Array.isArray(portfolio.open_positions)" in JS
    assert "portfolio.closed_trades" in JS
    assert "realizedFromTrades" in JS
    assert "unrealizedFromPositions" in JS
    assert "market_summary.bullish" in JS
    assert "current.current_regime" in JS
    assert "emergency?.emergency_stop" in JS
    assert "qualification.score" in JS
    assert "qualification_metrics.max_drawdown_pct" in JS

def test_strategy_reference_metrics_are_preserved():
    for heading in ("Version","Max DD","Avg Trade","Realized PnL","Profit Factor","Progress"):
        assert heading in PAGE
    assert "Avg Trade<b>" in JS
    assert "Max DD<b>" in JS


def test_dom_ids_are_unique_and_js_literal_targets_exist():
    ids=re.findall(r'id="([^"]+)"', PAGE)
    assert len(ids)==len(set(ids)), "Duplicate DOM id in Command Center"
    id_set=set(ids)
    literal_targets=set(re.findall(r'\$\("([A-Za-z0-9_-]+)"\)', JS))
    missing=sorted(x for x in literal_targets if x not in id_set)
    assert not missing, f"JavaScript targets missing from DOM: {missing}"

def test_every_navigation_target_exists():
    id_set=set(re.findall(r'id="([^"]+)"', PAGE))
    nav_targets=set(re.findall(r'data-nav="([^"]+)"', PAGE))
    assert nav_targets <= id_set


def test_performance_vault_equity_is_live_not_baked():
    assert 'id="equity-line"' in PAGE
    assert 'id="equity-area"' in PAGE
    assert "equitySeries" in JS
    assert "renderEquity" in JS
    assert "closed_trades" in JS
