import hashlib
import json

from python.long_duration_paper_models import (
    PaperSoakCheckpoint,
)


PAPER_SOAK_CHECKPOINT_VERSION = (
    "paper_soak_checkpoint_v1"
)


def source_fingerprint(rows):
    payload = json.dumps(
        list(rows),
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")

    return hashlib.sha256(
        payload
    ).hexdigest()


def create_paper_soak_checkpoint(
    *,
    rows,
    next_window_index,
    rows_processed,
    state,
):
    if next_window_index < 0:
        raise ValueError(
            "next_window_index cannot be negative"
        )

    if rows_processed < 0:
        raise ValueError(
            "rows_processed cannot be negative"
        )

    return PaperSoakCheckpoint(
        next_window_index=next_window_index,
        rows_processed=rows_processed,
        source_sha256=source_fingerprint(rows),
        state=dict(state),
    )


def validate_paper_soak_checkpoint(
    *,
    rows,
    checkpoint,
):
    if (
        source_fingerprint(rows)
        != checkpoint.source_sha256
    ):
        raise ValueError(
            "paper soak source drift detected"
        )

    if checkpoint.next_window_index < 0:
        raise ValueError(
            "invalid checkpoint window index"
        )

    if checkpoint.rows_processed < 0:
        raise ValueError(
            "invalid checkpoint row count"
        )

    return True
