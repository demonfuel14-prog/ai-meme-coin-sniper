from pathlib import Path

def test_phase23_runtime_worker_is_wired_without_http_patching():
    s=Path("run_bot.py").read_text(encoding="utf-8-sig")
    assert "start_worker()" in s
    assert "start_phase23_worker()" in s
    assert '@app.get("/phase22/win-rate")' in s
    assert '@app.get("/phase21/research")' in s
    assert "PHASE23_CONTROL_PASSWORD" not in s
    assert '@app.get("/phase23/evolution")' not in s

def test_phase23_http_control_plane_lives_in_dashboard():
    s=Path("dashboard.py").read_text(encoding="utf-8-sig")
    assert 'def phase23_evolution_status():' in s
    assert 'def phase23_evolution_promote():' in s
    assert '@app.route("/phase23/evolution")' in s
    assert '@app.route("/phase23/evolution/promote", methods=["POST"])' in s
    assert "CONTROL_PASSWORD" in s
    assert 'confirmation != "PROMOTE"' in s

def test_phase23_scanner_keeps_research_positions_priced():
    s=Path("python/meme_coin_scanner.py").read_text(encoding="utf-8-sig")
    assert "open_research_addresses" in s
    assert "candidate_scan_addresses.update(open_research_addresses())" in s

def test_phase23_dashboard_has_top5_manual_promotion():
    s=Path("dashboard.py").read_text(encoding="utf-8-sig")
    for x in ('id="phase23EvolutionPanel"','id="phase23Leaderboard"',"PROMOTE TO BOT",'/phase23/evolution/promote','confirmation: "PROMOTE"',"async function updatePhase23Evolution()"):
        assert x in s

def test_phase23_preserves_advanced_dashboard():
    s=Path("dashboard.py").read_text(encoding="utf-8-sig")
    for x in ('id="phase5ChampionVersion"',"Learning Engine","async function updateLearningEngine()","phase4ExperimentPanel","const formatWinRate = (value) =>",'id="phase21ResearchPanel"',"PRO TRADER FINAL POLISH"):
        assert x in s

def test_phase23_engine_uses_protected_transaction_and_no_live_authority():
    s=Path("python/phase23_evolution_engine.py").read_text(encoding="utf-8-sig").lower()
    assert "execute_atomic_champion_promotion" in s
    for x in ("send_transaction","sign_transaction","private_key","seed_phrase","wallet.connect"):
        assert x not in s


def test_phase23_rendered_javascript_preserves_newline_escapes():
    from dashboard import app as dashboard_app

    response = dashboard_app.test_client().get("/")
    assert response.status_code == 200

    html = response.get_data(as_text=True)

    # The browser must receive JS escape sequences, not literal newlines
    # inside quoted JavaScript strings.
    assert 'Champion?\\n\\n" +' in html
    assert 'data.strategy_id + "\\n" +' in html
    assert 'data.new_champion_version + "\\n\\n" +' in html

    assert 'Champion?\n\n" +' not in html
    assert 'data.strategy_id + "\n" +' not in html
    assert 'data.new_champion_version + "\n\n" +' not in html
