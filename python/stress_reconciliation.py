from dataclasses import dataclass
import hashlib
import json
from typing import Any
from typing import Mapping


STRESS_RECONCILIATION_VERSION = (
    "stress_reconciliation_v1"
)


@dataclass(frozen=True)
class ReconciliationItem:
    key: str
    classification: str


@dataclass(frozen=True)
class StressReconciliationReport:
    items: tuple[
        ReconciliationItem,
        ...,
    ]
    clean: bool
    automatic_repair_performed: bool = False


def _fingerprint(
    value: Any,
) -> str:
    payload = json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode()

    return hashlib.sha256(
        payload
    ).hexdigest()


def reconcile_stress_evidence(
    expected: Mapping[
        str,
        Any,
    ],
    actual: Mapping[
        str,
        Any,
    ],
) -> StressReconciliationReport:
    items = []

    for key in sorted(
        set(expected)
        | set(actual)
    ):
        if key not in actual:
            classification = "MISSING"

        elif key not in expected:
            classification = "EXTRA"

        elif (
            _fingerprint(
                expected[key]
            )
            != _fingerprint(
                actual[key]
            )
        ):
            classification = "DRIFTED"

        else:
            classification = "MATCH"

        items.append(
            ReconciliationItem(
                key=key,
                classification=classification,
            )
        )

    return StressReconciliationReport(
        items=tuple(items),
        clean=all(
            item.classification
            == "MATCH"
            for item in items
        ),
        automatic_repair_performed=False,
    )
