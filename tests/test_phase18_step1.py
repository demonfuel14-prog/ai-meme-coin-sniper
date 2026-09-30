from pathlib import Path

def test_phase18_checklist_and_frozen_phase17_contract_exist():
    text = Path("PHASE18_CHECKLIST.md").read_text(encoding="utf-8-sig")
    assert "Execution-Interface Simulator" in text
    assert "Simulation/paper-only" in text
    assert "live-order path is permitted" in text
    assert "20. Full regression" in text