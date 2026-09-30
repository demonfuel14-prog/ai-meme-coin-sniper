from python.drawdown_statistics import (
    analyze_drawdowns,
)


def test_drawdown_statistics():
    result = analyze_drawdowns(
        (100, 120, 90, 95, 130)
    )

    assert result.maximum_drawdown_pct == 25.0
    assert result.longest_underwater_observations == 2
    assert result.ending_equity == 130.0
    assert result.peak_equity == 130.0


def test_flat_curve_has_zero_drawdown():
    result = analyze_drawdowns(
        (100, 100, 100)
    )

    assert result.maximum_drawdown_pct == 0.0
