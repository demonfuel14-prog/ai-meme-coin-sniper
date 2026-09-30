from pathlib import Path


def test_phase20_runtime_integration_is_read_only_and_preserves_all_prior_phases():
    source = Path("run_bot.py").read_text(encoding="utf-8-sig")
    assert "from python.phase20_safety_review import phase20_status" in source
    assert '@app.get("/phase20/safety")' in source
    assert '@app.get("/phase19/acceptance")' in source
    assert '@app.get("/phase18/execution")' in source
    assert '@app.get("/phase17/security")' in source
    assert '@app.get("/phase16/monitoring")' in source
    assert '@app.get("/phase15/health")' in source
    assert "PHASE18_EXECUTION_INTERFACE.execute(" not in source
    assert "PHASE18_EXECUTION_INTERFACE.submit(" not in source
    assert "phase20_status()" in source