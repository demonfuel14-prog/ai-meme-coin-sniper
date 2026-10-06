from pathlib import Path
from command_center_preview import app
PAGE=Path("command_center/index.html").read_text(encoding="utf-8")
def test_exact_artwork_first_contract():
    assert "/command-center/assets/storyboard.jpg" in PAGE
    assert "/command-center/assets/strategy-hq.jpg" in PAGE
    assert 'class="screen campus"' in PAGE
    assert "overflow:hidden" in PAGE
    assert "scrollIntoView" not in PAGE
def test_all_clickable_buildings():
    for room in ("command","market","trading","strategy","research","risk","vault"):
        assert f'data-room="{room}"' in PAGE
    for name in ("Main Command Center","Market Radar","Live Trading Floor","Strategy HQ","AI Research Lab","Risk and Security Center","Performance Vault"):
        assert name in PAGE
def test_rooms_are_fullscreen_art_not_scroll_sections():
    assert 'class="screen facility"' in PAGE
    assert 'facility.classList.add("open")' in PAGE
    assert 'facility.classList.remove("open")' in PAGE
    assert 'background-size:300% 300%' in PAGE
def test_strategy_hq_uses_dedicated_exact_artwork_and_safe_control():
    assert 'data-room=strategy' in PAGE
    assert "strategy-hq.jpg" in PAGE
    for text in ("QUALIFIED required","Password gate","Explicit confirmation","Automatic promotion","Real-money execution","LOCKED"):
        assert text in PAGE
    assert 'fetch("/api/foundry/activate"' not in PAGE
def test_facility_api_sources():
    for endpoint in ("/api/foundry/strategy-hq","/api/multi-timeframe-momentum","/api/liquidity-quality","/api/market-regime-intelligence","/api/token-risk-intelligence","/api/data","/api/execution-metrics","/api/phase21-research","/api/learning-engine","/api/walk-forward-overfitting","/api/experiment-database","/api/emergency-stop/status","/api/champion-status","/api/historical-data"):
        assert endpoint in PAGE
def test_preview_server_and_safety():
    client=app.test_client()
    assert client.get("/").status_code==200
    h=client.get("/health").get_json()
    assert h["simulation_only"] is True
    hq=client.get("/api/foundry/strategy-hq").get_json()
    assert len(hq["top_candidates"])==5
    assert hq["automatic_champion_switching"] is False
    champion=client.get("/api/champion-status").get_json()
    assert champion["safety"]["automatic_champion_promotion_allowed"] is False
    assert champion["safety"]["real_money_execution_allowed"] is False
def test_no_mutating_api_calls():
    for endpoint in ("/api/foundry/activate","/api/foundry/rollback","/phase23/evolution/promote","/api/emergency-stop/activate","/api/emergency-stop/resume"):
        assert f'fetch("{endpoint}"' not in PAGE
def test_hash_and_escape_navigation():
    assert 'history.replaceState(null,"","#"+room)' in PAGE
    assert 'location.hash.slice(1)' in PAGE
    assert 'e.key==="Escape"' in PAGE
