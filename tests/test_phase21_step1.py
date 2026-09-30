from pathlib import Path
def test_step1():
 t=Path("PHASE21_CHECKLIST.md").read_text(encoding="utf-8-sig"); assert "Overnight Strategy Research" in t and "never automatically changed" in t