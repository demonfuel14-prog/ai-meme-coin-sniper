from python.long_duration_paper_config import (
    LongDurationPaperConfig,
)
from python.long_duration_paper_runner import (
    LongDurationPaperRunner,
)


def evaluator(rows, state, window):
    total = (
        state.get(
            "observations",
            0,
        )
        + len(rows)
    )

    return (
        {
            "rows": len(rows),
            "window": window.index,
        },
        {
            "observations": total,
        },
    )


def test_stateful_soak_runner_preserves_state():
    rows = tuple(
        {"x": index}
        for index in range(100)
    )

    runner = LongDurationPaperRunner(
        LongDurationPaperConfig(
            window_size=10,
            cycles=3,
            checkpoint_every_windows=5,
        )
    )

    result = runner.run(
        rows=rows,
        evaluator=evaluator,
    )

    assert result.stopped_early is False
    assert result.failures == 0
    assert result.windows_completed == 30

    assert (
        result.final_state["observations"]
        == 300
    )

    assert len(result.checkpoints) == 6


def test_runner_fails_closed_after_repeated_failures():
    rows = tuple(
        {"x": index}
        for index in range(100)
    )

    def failing_evaluator(rows, state, window):
        raise RuntimeError("simulated failure")

    runner = LongDurationPaperRunner(
        LongDurationPaperConfig(
            window_size=10,
            cycles=2,
            checkpoint_every_windows=5,
            max_consecutive_failures=2,
            max_total_failures=10,
        )
    )

    result = runner.run(
        rows=rows,
        evaluator=failing_evaluator,
    )

    assert result.stopped_early is True
    assert result.failures == 2
    assert result.windows_completed == 2
    assert len(result.incidents) == 2
