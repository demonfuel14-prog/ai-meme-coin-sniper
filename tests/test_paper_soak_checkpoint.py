import pytest

from python.paper_soak_checkpoint import (
    create_paper_soak_checkpoint,
    source_fingerprint,
    validate_paper_soak_checkpoint,
)


def test_source_fingerprint_is_deterministic():
    rows = (
        {"x": 1},
        {"x": 2},
    )

    assert (
        source_fingerprint(rows)
        == source_fingerprint(rows)
    )


def test_checkpoint_detects_source_drift():
    rows = (
        {"x": 1},
        {"x": 2},
    )

    checkpoint = create_paper_soak_checkpoint(
        rows=rows,
        next_window_index=1,
        rows_processed=1,
        state={
            "equity": 1000,
        },
    )

    assert validate_paper_soak_checkpoint(
        rows=rows,
        checkpoint=checkpoint,
    )

    with pytest.raises(ValueError):
        validate_paper_soak_checkpoint(
            rows=(
                {"x": 9},
                {"x": 2},
            ),
            checkpoint=checkpoint,
        )
