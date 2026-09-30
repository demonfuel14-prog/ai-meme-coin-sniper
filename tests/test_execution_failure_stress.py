from python.execution_failure_stress import (
    simulate_execution_failures,
)


def test_execution_failure_stress_is_deterministic():
    first = simulate_execution_failures(
        attempts=200,
        failure_probability=0.25,
        seed=11,
        scenario_id="failure_test",
    )

    second = simulate_execution_failures(
        attempts=200,
        failure_probability=0.25,
        seed=11,
        scenario_id="failure_test",
    )

    assert first == second

    assert (
        first.failures
        + first.successes
        == 200
    )
