from python.statistical_batch import (
    build_statistical_batch,
)


def test_statistical_batch_is_deterministic():
    first = build_statistical_batch(
        {
            "b": {"mean": 2},
            "a": {"mean": 1},
        }
    )

    second = build_statistical_batch(
        {
            "a": {"mean": 1},
            "b": {"mean": 2},
        }
    )

    assert first == second
    assert first.batch_id.startswith("stb_")


def test_changed_evidence_changes_fingerprint():
    first = build_statistical_batch(
        {"a": {"mean": 1}}
    )

    second = build_statistical_batch(
        {"a": {"mean": 2}}
    )

    assert first.fingerprint != second.fingerprint
