from pathlib import Path
from command_center_preview import app

PAGE = Path("command_center/index.html").read_text(encoding="utf-8")

def test_all_facilities_exist():
    for name in ("Strategy HQ","Market Radar","Live Trading Floor","AI Research Lab","Risk & Security Center","Performance Vault"):
        assert name in PAGE

def test_strategy_hq_contract_is_visible():
    for name in ("Top 5","WIN RATE","FEES","REALIZED PNL","PF / CONTROL","PROMISING","VALIDATION","SEALED_TESTING","QUALIFIED"):
        assert name in PAGE

def test_preview_has_no_live_activation_request():
    assert 'fetch("/api/foundry/activate"' not in PAGE
    assert "Activation is intentionally disabled in preview" in PAGE
    assert "No real-money execution" in PAGE

def test_all_facilities_have_api_sources():
    for endpoint in (
        "/api/foundry/strategy-hq","/api/multi-timeframe-momentum","/api/liquidity-quality",
        "/api/market-regime-intelligence","/api/token-risk-intelligence","/api/data",
        "/api/execution-metrics","/api/phase21-research","/api/learning-engine",
        "/api/walk-forward-overfitting","/api/experiment-database","/api/emergency-stop/status",
        "/api/champion-status","/api/historical-data",
    ):
        assert endpoint in PAGE

def test_preview_server_routes_are_healthy():
    client = app.test_client()
    assert client.get("/").status_code == 200
    health = client.get("/health").get_json()
    assert health["simulation_only"] is True
    hq = client.get("/api/foundry/strategy-hq").get_json()
    assert len(hq["top_candidates"]) == 5
    assert hq["automatic_champion_switching"] is False
    assert any(x["status"] == "QUALIFIED" for x in hq["top_candidates"])

def test_preview_safety_contract():
    client = app.test_client()
    champion = client.get("/api/champion-status").get_json()
    assert champion["safety"]["automatic_champion_promotion_allowed"] is False
    assert champion["safety"]["real_money_execution_allowed"] is False

def test_selected_campus_concept_and_navigation_contract():
    for text in (
        "AI SNIPER", "COMMAND CENTER", "MARKET RADAR", "STRATEGY HQ",
        "AI RESEARCH LAB", "LIVE TRADING FLOOR", "RISK & SECURITY",
        "PERFORMANCE VAULT", "ONE BOT. ONE MISSION. FIND. TRADE. PROFIT.",
    ):
        assert text in PAGE

def test_preview_excludes_all_mutating_api_calls():
    for endpoint in (
        "/api/foundry/activate", "/api/foundry/rollback",
        "/phase23/evolution/promote", "/api/emergency-stop/activate",
        "/api/emergency-stop/resume",
    ):
        assert f'fetch("{endpoint}"' not in PAGE


def test_reference_facility_navigation_is_clickable():
    for room in ("radar","trading","strategy","research","risk","vault"):
        assert f'data-room="{room}"' in PAGE
    assert "facility-nav" in PAGE
    assert "ONE BOT. ONE MISSION. FIND. TRADE. PROFIT." in PAGE
    assert "LIVE BOT STATUS" in PAGE

def test_each_reference_room_opens_fullscreen_facility_overlay():
    assert 'class="room-overlay"' in PAGE
    assert 'class="room-shell"' in PAGE
    for room in ("strategy","radar","trading","research","risk","vault"):
        assert f'data-room="{room}"' in PAGE


def test_all_six_facility_console_contracts():
    for text in (
        "MULTI-TIMEFRAME RADAR", "LIQUIDITY INTELLIGENCE", "BOT CORE",
        "POSITION MONITOR", "STRATEGY INSPECTION", "QUALIFIED STRATEGIES",
        "LEARNING ENGINE", "WALK-FORWARD LAB", "SECURITY CORE",
        "CAPITAL DEFENSE", "PERFORMANCE ARCHIVE", "PROFITABILITY RECORD",
    ):
        assert text in PAGE

def test_strategy_upgrade_control_stays_locked_in_preview():
    assert "UPGRADE BOT STRATEGY — LOCKED" in PAGE
    assert "Password gate" in PAGE
    assert "Explicit confirmation" in PAGE


def test_facility_deep_links_and_escape_navigation():
    assert 'history.replaceState(null,"","#"+room)' in PAGE
    assert 'location.hash.slice(1)' in PAGE
    assert 'e.key==="Escape"' in PAGE


def test_landing_page_is_fixed_campus_not_scroll_dashboard():
    assert 'class="campus-only"' in PAGE
    assert 'position:fixed;inset:0' in PAGE
    assert 'overflow:hidden' in PAGE
    assert 'class="room-overlay"' in PAGE
    assert 'class="back-campus"' in PAGE

def test_buildings_open_facility_overlays_instead_of_scrolling():
    assert 'document.querySelectorAll(".hotspot")' in PAGE
    assert 'openFacility(x.dataset.room)' in PAGE
    assert 'scrollIntoView' not in PAGE
    assert 'overlay.classList.add("open")' in PAGE
    assert 'overlay.classList.remove("open")' in PAGE
