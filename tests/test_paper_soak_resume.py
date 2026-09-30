from python.long_duration_paper_config import (
    LongDurationPaperConfig,
)
from python.long_duration_paper_runner import (
    LongDurationPaperRunner,
)
from python.paper_soak_resume import (
    build_paper_soak_resume_state,
)


def evaluator(rows, state, window):
    value = (
        state.get("value", 0)
        + len(rows)
    )

    return (
        {
            "value": value,
        },
        {
            "value": value,
        },
    )


def test_checkpoint_can_resume_deterministically():
    rows = tuple(
        {"x": index}
        for index in range(40)
    )

    runner = LongDurationPaperRunner(
        LongDurationPaperConfig(
            window_size=10,
            cycles=2,
            checkpoint_every_windows=2,
        )
    )

    full = runner.run(
        rows=rows,
        evaluator=evaluator,
    )

    checkpoint = full.checkpoints[0]

    resume = build_paper_soak_resume_state(
        rows=rows,
        checkpoint=checkpoint,
    )

    assert (
        resume["next_window_index"]
        == 2
    )

    resumed = runner.run(
        rows=rows,
        evaluator=evaluator,
        checkpoint=checkpoint,
    )

    assert (
        resumed.final_state
        == full.final_state
    )
