from pathlib import Path


def test_phase20_checklist_is_final_paper_only_review():
    text = Path("PHASE20_CHECKLIST.md").read_text(encoding="utf-8-sig")
    assert "Pre-Wallet Safety Review" in text
    assert "does not add a wallet" in text
    assert "live transition remains unauthorized" in text
    assert "20. Full regression" in text