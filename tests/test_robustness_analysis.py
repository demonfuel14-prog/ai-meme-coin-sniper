from python.robustness_analysis import (
    evaluate_robustness,
)


def test_robustness_analysis_is_deterministic():
    values = tuple(range(1, 101))

    first = evaluate_robustness(values)
    second = evaluate_robustness(values)

    assert first == second


def test_outlier_changes_untrimmed_more_than_trimmed():
    values = (
        1,
        2,
        3,
        4,
        5,
        1000,
    )

    report = evaluate_robustness(
        values,
        trim_fractions=(0.0, 0.2),
    )

    assert (
        report.estimates[0].estimate
        > report.estimates[1].estimate
    )

    assert report.estimate_range > 0
