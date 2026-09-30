from dataclasses import dataclass
from pathlib import Path

from python.paper_soak_storage import (
    load_paper_soak_batch,
)


PAPER_SOAK_STATUS_VERSION = "paper_soak_status_v1"


@dataclass(frozen=True)
class PaperSoakEvidenceStatus:
    version: str
    status: str
    verified_files: int
    invalid_files: int
    read_only: bool


def inspect_paper_soak_evidence(directory):
    directory = Path(directory)

    if directory.exists():
        files = tuple(
            sorted(directory.glob("psb_*.json"))
        )
    else:
        files = ()

    if not files:
        return PaperSoakEvidenceStatus(
            version=PAPER_SOAK_STATUS_VERSION,
            status="NO_RESULTS",
            verified_files=0,
            invalid_files=0,
            read_only=True,
        )

    verified = 0
    invalid = 0

    for path in files:
        try:
            load_paper_soak_batch(path)
            verified += 1
        except Exception:
            invalid += 1

    if invalid == 0:
        status = "HEALTHY"
    else:
        status = "DEGRADED"

    return PaperSoakEvidenceStatus(
        version=PAPER_SOAK_STATUS_VERSION,
        status=status,
        verified_files=verified,
        invalid_files=invalid,
        read_only=True,
    )
