from dataclasses import dataclass

import pytest

from python.paper_soak_fingerprint import (
    detect_paper_soak_drift,
    paper_soak_fingerprint,
)


@dataclass(frozen=True)
class ExampleEvidence:
    rows: int
    state: dict


def test_fingerprint_is_deterministic():
    first = {"b": 2, "a": 1}
    second = {"a": 1, "b": 2}

    assert paper_soak_fingerprint(first) == paper_soak_fingerprint(second)


def test_dataclass_is_supported():
    evidence = ExampleEvidence(
        rows=100,
        state={"equity_usd": 1000.0},
    )

    assert paper_soak_fingerprint(evidence) == paper_soak_fingerprint(evidence)


def test_identical_evidence_has_no_drift():
    report = detect_paper_soak_drift(
        {"rows": 100, "equity": 1000},
        {"equity": 1000, "rows": 100},
    )

    assert report.matches is True


def test_changed_evidence_detects_drift():
    report = detect_paper_soak_drift(
        {"rows": 100},
        {"rows": 101},
    )

    assert report.matches is False


def test_non_finite_values_fail_closed():
    with pytest.raises(ValueError):
        paper_soak_fingerprint({"value": float("nan")})
