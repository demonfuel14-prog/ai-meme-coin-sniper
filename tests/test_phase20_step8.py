from pathlib import Path
from python.phase20_safety_review import scan_runtime_source


def test_run_bot_remains_isolated_from_phase18_submit_and_execute():
    source = Path("run_bot.py").read_text(encoding="utf-8-sig")
    checks = {item.name: item.passed for item in scan_runtime_source(source)}
    assert checks["phase18_submit_not_called"] is True
    assert checks["phase18_execute_not_called"] is True
    assert "PHASE18_EXECUTION_INTERFACE.submit(" not in source
    assert "PHASE18_EXECUTION_INTERFACE.execute(" not in source