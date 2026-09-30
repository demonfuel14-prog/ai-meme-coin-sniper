from python.paper_soak_checkpoint import (
    validate_paper_soak_checkpoint,
)


PAPER_SOAK_RESUME_VERSION = (
    "paper_soak_resume_v1"
)


def build_paper_soak_resume_state(
    *,
    rows,
    checkpoint,
):
    validate_paper_soak_checkpoint(
        rows=rows,
        checkpoint=checkpoint,
    )

    return {
        "next_window_index":
            checkpoint.next_window_index,
        "rows_processed":
            checkpoint.rows_processed,
        "state":
            dict(checkpoint.state),
    }
