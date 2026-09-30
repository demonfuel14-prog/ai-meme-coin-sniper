from pathlib import Path


def test_phase17_checklist_has_twenty_steps_and_safety_boundary():
    text = Path("PHASE17_CHECKLIST.md").read_text(encoding="utf-8-sig")

    for step in range(1, 21):
        assert f"{step}." in text

    assert "Simulation/paper trading only" in text
    assert "must not be reset" in text
    assert "Automatic Champion promotion remains disabled" in text
    assert "Real-money execution remains disabled" in text
    assert "private-key" in text