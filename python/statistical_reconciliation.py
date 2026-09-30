from dataclasses import dataclass

from python.paper_soak_fingerprint import (
    paper_soak_fingerprint,
)


STATISTICAL_RECONCILIATION_VERSION = (
    "statistical_reconciliation_v1"
)


@dataclass(frozen=True)
class StatisticalReconciliationItem:
    evidence_id: str
    status: str


@dataclass(frozen=True)
class StatisticalReconciliationReport:
    items: tuple[StatisticalReconciliationItem, ...]
    matches: int
    missing: int
    extra: int
    drifted: int
    automatic_repair_performed: bool = False


def reconcile_statistical_evidence(
    expected,
    actual,
):
    identifiers = sorted(
        set(expected)
        | set(actual)
    )

    items = []

    for evidence_id in identifiers:
        if evidence_id not in actual:
            status = "MISSING"

        elif evidence_id not in expected:
            status = "EXTRA"

        elif (
            paper_soak_fingerprint(
                expected[evidence_id]
            )
            != paper_soak_fingerprint(
                actual[evidence_id]
            )
        ):
            status = "DRIFTED"

        else:
            status = "MATCH"

        items.append(
            StatisticalReconciliationItem(
                evidence_id=evidence_id,
                status=status,
            )
        )

    return StatisticalReconciliationReport(
        items=tuple(items),
        matches=sum(
            item.status == "MATCH"
            for item in items
        ),
        missing=sum(
            item.status == "MISSING"
            for item in items
        ),
        extra=sum(
            item.status == "EXTRA"
            for item in items
        ),
        drifted=sum(
            item.status == "DRIFTED"
            for item in items
        ),
        automatic_repair_performed=False,
    )
