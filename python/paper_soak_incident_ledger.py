import hashlib

from python.long_duration_paper_models import (
    PaperSoakIncident,
)


PAPER_SOAK_INCIDENT_LEDGER_VERSION = (
    "paper_soak_incident_ledger_v1"
)


def create_soak_incident(
    *,
    window_index,
    category,
    message,
):
    if window_index < 0:
        raise ValueError(
            "window_index must be non-negative"
        )

    if not category or not message:
        raise ValueError(
            "category and message required"
        )

    payload = (
        f"{window_index}|"
        f"{category}|"
        f"{message}"
    ).encode("utf-8")

    incident_id = (
        "psi_"
        + hashlib.sha256(
            payload
        ).hexdigest()[:24]
    )

    return PaperSoakIncident(
        incident_id=incident_id,
        window_index=window_index,
        category=category,
        message=message,
    )


def deduplicate_incidents(
    incidents,
):
    result = {}

    for incident in incidents:
        result[
            incident.incident_id
        ] = incident

    return tuple(
        result[key]
        for key in sorted(result)
    )
