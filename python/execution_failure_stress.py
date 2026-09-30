from dataclasses import dataclass

from python.deterministic_fault_injector import (
    DeterministicFaultInjector,
)


EXECUTION_FAILURE_STRESS_VERSION = (
    "execution_failure_stress_v1"
)


@dataclass(frozen=True)
class ExecutionFailureSummary:
    attempts: int
    failures: int
    successes: int
    failure_rate: float


def simulate_execution_failures(
    *,
    attempts: int,
    failure_probability: float,
    seed: int,
    scenario_id: str,
) -> ExecutionFailureSummary:
    if attempts < 0:
        raise ValueError(
            "attempts must be non-negative"
        )

    injector = DeterministicFaultInjector(
        seed
    )

    failures = sum(
        injector.should_inject(
            scenario_id=scenario_id,
            event_index=index,
            channel="execution_failure",
            probability=failure_probability,
        )
        for index in range(attempts)
    )

    return ExecutionFailureSummary(
        attempts=attempts,
        failures=failures,
        successes=attempts - failures,
        failure_rate=(
            failures / attempts
            if attempts
            else 0.0
        ),
    )
