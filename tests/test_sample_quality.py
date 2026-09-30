from python.sample_quality import (
    evaluate_sample_quality,
    valid_numeric_sample,
)


def test_invalid_values_are_excluded():
    values = (
        1,
        2.5,
        None,
        "bad",
        float("nan"),
        float("inf"),
        True,
    )

    assert valid_numeric_sample(values) == (
        1.0,
        2.5,
    )


def test_sample_quality_reports_sufficiency():
    report = evaluate_sample_quality(
        range(50),
        minimum_required=30,
    )

    assert report.valid_observations == 50
    assert report.invalid_observations == 0
    assert report.sufficient is True


def test_small_sample_is_not_marked_sufficient():
    report = evaluate_sample_quality(
        range(10),
        minimum_required=30,
    )

    assert report.sufficient is False
