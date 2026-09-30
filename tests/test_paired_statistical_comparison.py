from python.paired_statistical_comparison import (
    compare_paired_evidence,
)


def test_paired_comparison_is_deterministic():
    reference = tuple(range(1, 51))
    comparison = tuple(
        value + (value % 3)
        for value in reference
    )

    first = compare_paired_evidence(
        reference,
        comparison,
        iterations=500,
        seed=7,
    )

    second = compare_paired_evidence(
        reference,
        comparison,
        iterations=500,
        seed=7,
    )

    assert first == second
    assert first.sample_size == 50


def test_comparison_reports_difference_without_selecting_winner():
    result = compare_paired_evidence(
        (1, 2, 3, 4),
        (2, 3, 4, 5),
        iterations=200,
        seed=1,
    )

    assert result.mean_difference == 1.0
    assert not hasattr(result, "winner")
