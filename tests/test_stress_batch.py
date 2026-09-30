from python.stress_batch import (
    run_seed_batch,
)


def test_batch_fingerprint_is_deterministic():
    first = run_seed_batch(
        [
            1,
            2,
            3,
        ],
        lambda seed: {
            "value": seed * 2,
        },
    )

    second = run_seed_batch(
        [
            1,
            2,
            3,
        ],
        lambda seed: {
            "value": seed * 2,
        },
    )

    assert first == second

    assert first.batch_id.startswith(
        "sfb_"
    )
