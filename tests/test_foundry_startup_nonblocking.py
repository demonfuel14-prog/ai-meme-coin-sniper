import threading
import time

import python.foundry_runtime_orchestrator as orchestrator


def _cleanup_worker():
    orchestrator.stop_worker()
    worker = orchestrator._worker
    if worker is not None:
        worker.join(timeout=2.0)
    orchestrator._worker = None
    orchestrator._stop.clear()


def test_foundry_worker_startup_does_not_block_on_research_cycle(
    monkeypatch,
    tmp_path,
):
    _cleanup_worker()

    entered = threading.Event()
    release = threading.Event()

    monkeypatch.setattr(
        orchestrator,
        "_data_path",
        lambda name: tmp_path / name,
    )

    monkeypatch.setenv(
        "FOUNDRY_ORCHESTRATOR_INTERVAL_SECONDS",
        "60",
    )

    monkeypatch.setenv(
        "FOUNDRY_ORCHESTRATOR_STARTUP_DELAY_SECONDS",
        "0",
    )

    def slow_research_cycle():
        entered.set()
        release.wait(timeout=5.0)
        return {
            "status": "READY",
            "ready": True,
        }

    monkeypatch.setattr(
        orchestrator,
        "run_foundry_cycle",
        slow_research_cycle,
    )

    started = time.perf_counter()

    try:
        report = orchestrator.start_worker()
        elapsed = time.perf_counter() - started

        assert elapsed < 0.5
        assert report["status"] in {
            "STARTING",
            "READY",
            "DEGRADED",
        }

        assert entered.wait(timeout=1.0)
        assert orchestrator._worker is not None
        assert orchestrator._worker.is_alive()

    finally:
        release.set()
        _cleanup_worker()


def test_start_worker_has_no_inline_foundry_cycle():
    import inspect

    source = inspect.getsource(
        orchestrator.start_worker
    )

    assert "initial = run_foundry_cycle()" not in source
    assert "target=_worker_loop" in source


def test_worker_loop_has_bounded_startup_delay():
    import inspect

    source = inspect.getsource(
        orchestrator._worker_loop
    )

    assert (
        "FOUNDRY_ORCHESTRATOR_STARTUP_DELAY_SECONDS"
        in source
    )
    assert "_stop.wait(startup_delay)" in source
    assert "_stop.wait(interval_seconds)" in source