from types import SimpleNamespace

from python.paper_soak_health import (
    summarize_paper_soak_health,
)


def test_healthy_soak_summary():
    result = SimpleNamespace(
        stopped_early=False,
        windows_completed=2,
        rows_processed=20,
        window_results=(
            SimpleNamespace(passed=True),
            SimpleNamespace(passed=True),
        ),
    )

    health = summarize_paper_soak_health(
        result
    )

    assert health.status == "HEALTHY"
    assert health.failure_rate == 0


def test_failed_window_marks_run_degraded():
    result = SimpleNamespace(
        stopped_early=False,
        windows_completed=2,
        rows_processed=10,
        window_results=(
            SimpleNamespace(passed=True),
            SimpleNamespace(passed=False),
        ),
    )

    health = summarize_paper_soak_health(
        result
    )

    assert health.status == "DEGRADED"
    assert health.failed_windows == 1
    assert health.failure_rate == 0.5
