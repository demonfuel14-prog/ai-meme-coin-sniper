from pathlib import Path

from python.stress_storage import (
    load_stress_document,
)


STRESS_STATUS_VERSION = (
    "stress_status_v1"
)


def read_stress_status(
    directory,
) -> dict:
    directory = Path(
        directory
    )

    files = (
        sorted(
            directory.glob(
                "sfb_*.json"
            )
        )
        if directory.exists()
        else []
    )

    healthy = 0
    degraded = 0

    for path in files:
        try:
            load_stress_document(
                path
            )

            healthy += 1

        except (
            OSError,
            ValueError,
            TypeError,
        ):
            degraded += 1

    if not files:
        status = "NO_RESULTS"

    elif degraded:
        status = "DEGRADED"

    else:
        status = "HEALTHY"

    return {
        "status_version":
            STRESS_STATUS_VERSION,
        "status":
            status,
        "files":
            len(files),
        "healthy_files":
            healthy,
        "degraded_files":
            degraded,
        "read_only":
            True,
    }
