from dataclasses import dataclass

from python.paper_soak_fingerprint import (
    paper_soak_fingerprint,
)


PAPER_SOAK_BATCH_VERSION = "paper_soak_batch_v1"


@dataclass(frozen=True)
class PaperSoakBatchEntry:
    scenario_id: str
    evidence_fingerprint: str


@dataclass(frozen=True)
class PaperSoakBatch:
    version: str
    batch_id: str
    entries: tuple[PaperSoakBatchEntry, ...]
    fingerprint: str


def build_paper_soak_batch(scenario_evidence):
    if not scenario_evidence:
        raise ValueError("scenario evidence required")

    entries = []

    for scenario_id in sorted(scenario_evidence):
        if not isinstance(scenario_id, str) or not scenario_id.strip():
            raise ValueError(
                "scenario IDs must be non-empty strings"
            )

        entries.append(
            PaperSoakBatchEntry(
                scenario_id=scenario_id,
                evidence_fingerprint=paper_soak_fingerprint(
                    scenario_evidence[scenario_id]
                ),
            )
        )

    entries = tuple(entries)

    payload = {
        "version": PAPER_SOAK_BATCH_VERSION,
        "entries": [
            {
                "scenario_id": entry.scenario_id,
                "evidence_fingerprint": entry.evidence_fingerprint,
            }
            for entry in entries
        ],
    }

    fingerprint = paper_soak_fingerprint(payload)

    return PaperSoakBatch(
        version=PAPER_SOAK_BATCH_VERSION,
        batch_id="psb_" + fingerprint[:24],
        entries=entries,
        fingerprint=fingerprint,
    )
