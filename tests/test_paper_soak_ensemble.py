import pytest

from python.paper_soak_ensemble import (
    run_paper_soak_ensemble,
)


def test_seed_ensemble_is_reproducible():
    first = run_paper_soak_ensemble(
        (1, 2, 3, 4),
        lambda seed: {
            "value": seed * 10,
        },
    )

    second = run_paper_soak_ensemble(
        (1, 2, 3, 4),
        lambda seed: {
            "value": seed * 10,
        },
    )

    assert first == second
    assert (
        first.fingerprint
        == second.fingerprint
    )


def test_seed_order_changes_fingerprint():
    first = run_paper_soak_ensemble(
        (1, 2, 3),
        lambda seed: {
            "value": seed,
        },
    )

    second = run_paper_soak_ensemble(
        (3, 2, 1),
        lambda seed: {
            "value": seed,
        },
    )

    assert (
        first.fingerprint
        != second.fingerprint
    )


def test_duplicate_seeds_fail_closed():
    with pytest.raises(ValueError):
        run_paper_soak_ensemble(
            (1, 1),
            lambda seed: {
                "value": seed,
            },
        )
