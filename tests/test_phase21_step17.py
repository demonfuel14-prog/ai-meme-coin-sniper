from pathlib import Path
def test_step17():
 t=Path("python/phase21_overnight_research.py").read_text(); assert "except Exception:pass" in t and "daemon=True" in t