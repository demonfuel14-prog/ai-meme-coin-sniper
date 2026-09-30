from dataclasses import dataclass
from pathlib import Path

from python.statistical_storage import (
    load_statistical_evidence,
)


STATISTICAL_STATUS_VERSION = (
    "statistical_status_v1"
)


@dataclass(frozen=True)
class StatisticalEvidenceStatus:
    version: str
    status: str
    verified_files: int
    invalid_files: int
    read_only: bool


def inspect_statistical_evidence(
    directory,
):
    directory = Path(directory)

    if directory.exists():
        files = tuple(
            sorted(
                directory.glob(
                    "stb_*.json"
                )
            )
        )
    else:
        files = ()

    if not files:
        return StatisticalEvidenceStatus(
            version=STATISTICAL_STATUS_VERSION,
            status="NO_RESULTS",
            verified_files=0,
            invalid_files=0,
            read_only=True,
        )

    verified = 0
    invalid = 0

    for path in files:
        try:
            load_statistical_evidence(
                path
            )
            verified += 1
        except Exception:
            invalid += 1

    return StatisticalEvidenceStatus(
        version=STATISTICAL_STATUS_VERSION,
        status=(
            "HEALTHY"
            if invalid == 0
            else "DEGRADED"
        ),
        verified_files=verified,
        invalid_files=invalid,
        read_only=True,
    )
