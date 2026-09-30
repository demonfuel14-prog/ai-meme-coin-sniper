from python.deterministic_fault_injector import (
    DeterministicFaultInjector,
)


def test_fault_injection_is_deterministic():
    injector = DeterministicFaultInjector(
        9
    )

    first = [
        injector.should_inject(
            scenario_id="scenario",
            event_index=index,
            channel="execution",
            probability=0.4,
        )
        for index in range(100)
    ]

    second = [
        injector.should_inject(
            scenario_id="scenario",
            event_index=index,
            channel="execution",
            probability=0.4,
        )
        for index in range(100)
    ]

    assert first == second
    assert 0 < sum(first) < 100
