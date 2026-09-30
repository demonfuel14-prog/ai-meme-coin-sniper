from python.seed_ensemble_statistics import (
    analyze_seed_ensemble,
)


def test_seed_ensemble_statistics():
    result = analyze_seed_ensemble(
        {
            3: 30,
            1: 10,
            2: 20,
        }
    )

    assert result.seed_count == 3
    assert result.statistics.mean == 20.0
    assert result.between_seed_range == 20.0
