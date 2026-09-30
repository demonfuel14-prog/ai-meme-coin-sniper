from dataclasses import dataclass


PAPER_SOAK_HEALTH_VERSION = (
    "paper_soak_health_v1"
)


@dataclass(frozen=True)
class PaperSoakHealth:
    status: str
    windows_completed: int
    passed_windows: int
    failed_windows: int
    rows_processed: int
    failure_rate: float


def summarize_paper_soak_health(
    result,
):
    passed = sum(
        bool(window.passed)
        for window in result.window_results
    )

    failed = (
        result.windows_completed
        - passed
    )

    if result.stopped_early:
        status = "FAILED"

    elif failed:
        status = "DEGRADED"

    else:
        status = "HEALTHY"

    return PaperSoakHealth(
        status=status,
        windows_completed=result.windows_completed,
        passed_windows=passed,
        failed_windows=failed,
        rows_processed=result.rows_processed,
        failure_rate=(
            failed / result.windows_completed
            if result.windows_completed
            else 0.0
        ),
    )
