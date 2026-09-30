from python.paper_soak_incident_ledger import (
    create_soak_incident,
    deduplicate_incidents,
)


def test_incidents_are_deterministic():
    first = create_soak_incident(
        window_index=1,
        category="TEST",
        message="failure",
    )

    second = create_soak_incident(
        window_index=1,
        category="TEST",
        message="failure",
    )

    assert first == second


def test_duplicate_incidents_are_removed():
    first = create_soak_incident(
        window_index=1,
        category="TEST",
        message="failure",
    )

    second = create_soak_incident(
        window_index=1,
        category="TEST",
        message="failure",
    )

    assert len(
        deduplicate_incidents(
            (first, second)
        )
    ) == 1
