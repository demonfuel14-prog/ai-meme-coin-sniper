import pytest

from python.bounded_soak_evidence import (
    BoundedSoakEvidence,
)


def test_evidence_memory_is_bounded():
    evidence = BoundedSoakEvidence(
        100
    )

    for index in range(10000):
        evidence.append(index)

    assert len(evidence) == 100
    assert evidence.total_seen == 10000
    assert evidence.snapshot()[0] == 9900
    assert evidence.snapshot()[-1] == 9999


def test_invalid_evidence_limit_fails_closed():
    with pytest.raises(ValueError):
        BoundedSoakEvidence(0)
