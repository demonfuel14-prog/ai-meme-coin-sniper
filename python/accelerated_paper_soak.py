from python.long_duration_paper_config import (
    LongDurationPaperConfig,
)
from python.long_duration_paper_runner import (
    LongDurationPaperRunner,
)
from python.paper_soak_health import (
    summarize_paper_soak_health,
)
from python.paper_soak_invariants import (
    check_paper_soak_invariants,
)


ACCELERATED_PAPER_SOAK_VERSION = (
    "accelerated_paper_soak_v1"
)


def run_accelerated_paper_soak(
    *,
    rows,
    evaluator,
    initial_state=None,
    window_size=100,
    cycles=100,
):
    runner = LongDurationPaperRunner(
        LongDurationPaperConfig(
            window_size=window_size,
            cycles=cycles,
            checkpoint_every_windows=10,
        )
    )

    result = runner.run(
        rows=rows,
        evaluator=evaluator,
        initial_state=initial_state,
    )

    health = summarize_paper_soak_health(
        result
    )

    invariants = check_paper_soak_invariants(
        result
    )

    return {
        "version":
            ACCELERATED_PAPER_SOAK_VERSION,
        "result":
            result,
        "health":
            health,
        "invariants":
            invariants,
    }
