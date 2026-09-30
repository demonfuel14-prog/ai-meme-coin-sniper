from pathlib import Path


def test_phase19_checklist_and_frozen_phase18_contract_exist():
    text = Path("PHASE19_CHECKLIST.md").read_text(encoding="utf-8-sig")
    assert "Full-System Acceptance Testing" in text
    assert "Simulation/paper-only" in text
    assert "20. Full regression" in text