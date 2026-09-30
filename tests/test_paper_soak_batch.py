import pytest

from python.paper_soak_batch import (
    PAPER_SOAK_BATCH_VERSION,
    build_paper_soak_batch,
)


def test_batch_is_deterministic():
    first = build_paper_soak_batch(
        {
            "baseline": {"rows": 100},
            "stress": {"rows": 200},
        }
    )

    second = build_paper_soak_batch(
        {
            "stress": {"rows": 200},
            "baseline": {"rows": 100},
        }
    )

    assert first == second
    assert first.version == PAPER_SOAK_BATCH_VERSION
    assert first.batch_id.startswith("psb_")


def test_changed_evidence_changes_batch():
    first = build_paper_soak_batch(
        {"baseline": {"rows": 100}}
    )

    second = build_paper_soak_batch(
        {"baseline": {"rows": 101}}
    )

    assert first.fingerprint != second.fingerprint
    assert first.batch_id != second.batch_id


def test_entries_are_sorted():
    batch = build_paper_soak_batch(
        {
            "z": {"value": 1},
            "a": {"value": 2},
            "m": {"value": 3},
        }
    )

    assert [entry.scenario_id for entry in batch.entries] == [
        "a",
        "m",
        "z",
    ]


def test_empty_batch_fails_closed():
    with pytest.raises(ValueError):
        build_paper_soak_batch({})
