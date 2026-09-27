from python.feature_analysis import (
    FEATURE_ANALYSIS_VERSION,
    analyze_feature,
    analyze_features,
)


def _row(
    feature_value,
    pnl,
    outcome,
):
    return {
        "features": {
            "score": feature_value,
        },
        "labels": {
            "realized_pnl_usd": pnl,
            "outcome": outcome,
        },
    }


def test_feature_analysis_separates_wins_and_losses():
    rows = [
        _row(80, 20, "win"),
        _row(70, 10, "win"),
        _row(60, -10, "loss"),
        _row(50, -20, "loss"),
    ]

    result = analyze_feature(
        rows,
        "score",
        minimum_samples=2,
    )

    assert result["available"] == 4
    assert result["winner_samples"] == 2
    assert result["loser_samples"] == 2
    assert result["winner_mean"] == 75
    assert result["loser_mean"] == 55
    assert (
        result["winner_minus_loser_mean"]
        == 20
    )
    assert result["enough_data"] is True


def test_feature_analysis_ignores_missing_values():
    rows = [
        _row(80, 10, "win"),
        _row(None, -5, "loss"),
    ]

    result = analyze_feature(
        rows,
        "score",
        minimum_samples=1,
    )

    assert result["total_rows"] == 2
    assert result["available"] == 1
    assert result["missing"] == 1
    assert result["coverage_pct"] == 50.0


def test_feature_analysis_preserves_zero():
    rows = [
        _row(0, -10, "loss"),
        _row(10, 10, "win"),
    ]

    result = analyze_feature(
        rows,
        "score",
        minimum_samples=2,
    )

    assert result["available"] == 2
    assert result["overall_mean"] == 5
    assert result["loser_mean"] == 0


def test_feature_analysis_requires_minimum_evidence():
    rows = [
        _row(80, 10, "win"),
        _row(60, -10, "loss"),
    ]

    result = analyze_feature(
        rows,
        "score",
        minimum_samples=5,
    )

    assert result["enough_data"] is False
    assert result["pnl_correlation"] is None


def test_analyze_features_reports_unavailable_features():
    dataset = {
        "schema_version":
            "learning_dataset_v1",
        "rows": [
            _row(80, 10, "win"),
            _row(60, -10, "loss"),
        ],
    }

    result = analyze_features(
        dataset,
        minimum_samples=2,
    )

    assert (
        result["analysis_version"]
        == FEATURE_ANALYSIS_VERSION
    )
    assert result["rows_analyzed"] == 2
    assert "score" in result["usable_features"]
    assert (
        "volume_24h_at_entry"
        in result["unavailable_features"]
    )
