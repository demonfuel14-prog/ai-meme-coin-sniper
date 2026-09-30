from pathlib import Path

def test_phase18_runtime_integration_is_read_only_and_preserves_prior_phases():
    source = Path("run_bot.py").read_text(encoding="utf-8-sig")
    assert "from python.phase18_execution_interface import (" in source
    assert "PHASE18_EXECUTION_INTERFACE = ExecutionInterfaceSimulator()" in source
    assert '@app.get("/phase18/execution")' in source
    assert '@app.get("/phase17/security")' in source
    assert '@app.get("/phase16/monitoring")' in source
    assert '@app.get("/phase15/health")' in source
    assert "initialize_phase17_security()" in source
    assert "initialize_phase16_monitoring(" in source
    assert "initialize_production_runtime()" in source
    assert "perform_startup_rollover_if_requested" in source
    # Phase 18 must not replace the existing paper-trading execution path.
    assert "PHASE18_EXECUTION_INTERFACE.execute(" not in source
    assert "PHASE18_EXECUTION_INTERFACE.submit(" not in source