from dataclasses import asdict, dataclass, is_dataclass

from python.paper_soak_fingerprint import (
    paper_soak_fingerprint,
)


STATISTICAL_BATCH_VERSION = (
    "statistical_batch_v1"
)


@dataclass(frozen=True)
class StatisticalBatchEntry:
    evidence_id: str
    fingerprint: str


@dataclass(frozen=True)
class StatisticalBatch:
    version: str
    batch_id: str
    entries: tuple[StatisticalBatchEntry, ...]
    fingerprint: str


def _normalize(value):
    if is_dataclass(value):
        return asdict(value)

    return value


def build_statistical_batch(
    evidence,
):
    if not evidence:
        raise ValueError(
            "statistical evidence required"
        )

    entries = []

    for evidence_id in sorted(evidence):
        if (
            not isinstance(evidence_id, str)
            or not evidence_id.strip()
        ):
            raise ValueError(
                "evidence IDs must be non-empty strings"
            )

        entries.append(
            StatisticalBatchEntry(
                evidence_id=evidence_id,
                fingerprint=paper_soak_fingerprint(
                    _normalize(
                        evidence[evidence_id]
                    )
                ),
            )
        )

    entries = tuple(entries)

    payload = {
        "version":
            STATISTICAL_BATCH_VERSION,
        "entries": [
            {
                "evidence_id":
                    item.evidence_id,
                "fingerprint":
                    item.fingerprint,
            }
            for item in entries
        ],
    }

    fingerprint = paper_soak_fingerprint(
        payload
    )

    return StatisticalBatch(
        version=STATISTICAL_BATCH_VERSION,
        batch_id=(
            "stb_"
            + fingerprint[:24]
        ),
        entries=entries,
        fingerprint=fingerprint,
    )
