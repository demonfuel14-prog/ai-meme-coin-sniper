from pathlib import Path

def test_command_center_preview_exists():
    page = Path("command_center/index.html").read_text(encoding="utf-8")
    for name in ("Strategy HQ","Market Radar","Live Trading Floor","AI Research Lab","Risk & Security Center","Performance Vault"):
        assert name in page
    assert "SIMULATION ONLY" in page
    assert "Top 5 Candidates" in page

def test_preview_has_no_live_activation_request():
    page = Path("command_center/index.html").read_text(encoding="utf-8")
    assert 'fetch("/api/foundry/activate"' not in page
    assert 'disabled title="Preview only' in page
