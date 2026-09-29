from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from python.experiment_database_contract import EXPERIMENT_DATABASE_FILENAME
from python.experiment_database import open_experiment_database
from python.experiment_database_query import get_experiment_record, search_experiment_records
from python.experiment_lifecycle_linkage import search_proposal_experiment_lifecycles
from python.storage_paths import data_path


NEGATIVE_EXPERIMENT_MEMORY_VERSION = "negative_experiment_memory_v1"
TESTED_REJECTION = "TESTED_REJECTION"
PROPOSAL_ONLY_NEGATIVE = "PROPOSAL_ONLY_NEGATIVE"
NEGATIVE_CLASSIFICATIONS = frozenset({TESTED_REJECTION, PROPOSAL_ONLY_NEGATIVE})
PROPOSAL_ONLY_NEGATIVE_STATUSES = frozenset({"ARCHIVED_TEST", "ARCHIVED_CONFIG_MISMATCH"})

DATABASE_CONTROL_AUTHORITY = False
AUTOMATIC_CHAMPION_PROMOTION_ALLOWED = False
UNATTENDED_PROMOTION_ALLOWED = False
AUTOMATIC_ROLLBACK_ALLOWED = False
REAL_MONEY_EXECUTION_ALLOWED = False

EXPERIMENT_DATABASE_PATH = data_path(EXPERIMENT_DATABASE_FILENAME)
PROPOSAL_HISTORY_PATH = data_path("strategy_proposal_history.json")
PROMOTION_AUDIT_PATH = data_path("promotion_audit_history.json")

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class NegativeExperimentMemoryError(RuntimeError):
    pass


def _require_text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise NegativeExperimentMemoryError(f"{field} must be a non-empty string")
    return value


def _validate_limit(value: Any, field: str = "record_limit") -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 100:
        raise NegativeExperimentMemoryError(f"{field} must be an integer from 1 through 100")
    return value


def _configuration_fingerprint(record: dict[str, Any]) -> str:
    fingerprints = record.get("fingerprints")
    if not isinstance(fingerprints, dict):
        raise NegativeExperimentMemoryError("experiment record is missing fingerprints")
    fingerprint = fingerprints.get("challenger_configuration_fingerprint")
    if not isinstance(fingerprint, str) or _SHA256_RE.fullmatch(fingerprint) is None:
        raise NegativeExperimentMemoryError("invalid Challenger configuration fingerprint")
    return fingerprint



def _all_experiment_records(database_path: str | Path) -> list[dict[str, Any]]:
    connection = open_experiment_database(database_path, read_only=True)
    try:
        rows = connection.execute(
            "SELECT record_id FROM experiment_records ORDER BY record_id"
        ).fetchall()
    finally:
        connection.close()

    records: list[dict[str, Any]] = []
    for row in rows:
        record = get_experiment_record(
            str(row[0]),
            database_path=database_path,
            include_fingerprints=True,
        )
        if record is None:
            raise NegativeExperimentMemoryError(
                f"experiment record disappeared during read-only lookup: {row[0]}"
            )
        records.append(record)
    return records


def _experiment_sort_key(record: dict[str, Any]) -> tuple[str, str, str]:
    timestamp = (
        record.get("completed_at")
        or record.get("started_at")
        or record.get("source_imported_at")
        or ""
    )
    return (str(timestamp), str(record.get("test_id") or ""), str(record.get("record_id") or ""))


def _summarize_rejected_records(
    records: list[dict[str, Any]],
    *,
    require_single_proposal: bool = True,
) -> dict[str, Any]:
    if not records:
        raise NegativeExperimentMemoryError("tested rejection has no immutable experiment evidence")

    proposal_ids: set[str] = set()
    test_ids: set[str] = set()
    fingerprints: set[str] = set()
    source_kinds: set[str] = set()
    lifecycle_statuses: set[str] = set()
    decisions: set[str] = set()

    for record in records:
        proposal_id = _require_text(record.get("proposal_id"), "proposal_id")
        test_id = _require_text(record.get("test_id"), "test_id")
        record_id = _require_text(record.get("record_id"), "record_id")
        decision = _require_text(record.get("decision"), "decision")
        lifecycle_status = _require_text(record.get("lifecycle_status"), "lifecycle_status")
        source_kind = _require_text(record.get("source_kind"), "source_kind")
        _ = record_id

        proposal_ids.add(proposal_id)
        test_ids.add(test_id)
        decisions.add(decision)
        lifecycle_statuses.add(lifecycle_status)
        source_kinds.add(source_kind)
        fingerprints.add(_configuration_fingerprint(record))

    if require_single_proposal and len(proposal_ids) != 1:
        raise NegativeExperimentMemoryError("rejected evidence spans multiple proposal IDs")
    if decisions != {"REJECTED"}:
        raise NegativeExperimentMemoryError(
            f"negative memory requires only REJECTED decisions; got {sorted(decisions)!r}"
        )
    if lifecycle_statuses != {"DECIDED"}:
        raise NegativeExperimentMemoryError(
            f"rejected evidence must be terminal DECIDED history; got {sorted(lifecycle_statuses)!r}"
        )

    ordered = sorted(records, key=_experiment_sort_key, reverse=True)
    latest = ordered[0]

    evidence = []
    for record in ordered:
        evidence.append(
            {
                "record_id": record["record_id"],
                "test_id": record["test_id"],
                "source_record_id": record.get("source_record_id"),
                "source_kind": record.get("source_kind"),
                "source_locator": record.get("source_locator"),
                "source_hash": record.get("source_hash"),
                "decision": record.get("decision"),
                "lifecycle_status": record.get("lifecycle_status"),
                "completed_at": record.get("completed_at"),
                "started_at": record.get("started_at"),
                "challenger_configuration_fingerprint": _configuration_fingerprint(record),
                "metrics": record.get("metrics"),
                "experiment_payload": record.get("experiment_payload"),
                "fingerprints": record.get("fingerprints"),
            }
        )

    return {
        "immutable_experiment_revision_count": len(records),
        "unique_test_count": len(test_ids),
        "test_ids": sorted(test_ids),
        "experiment_decisions": sorted(decisions),
        "lifecycle_statuses": sorted(lifecycle_statuses),
        "source_kinds": sorted(source_kinds),
        "challenger_configuration_fingerprints": sorted(fingerprints),
        "unique_configuration_count": len(fingerprints),
        "latest_record_id": latest["record_id"],
        "latest_test_id": latest["test_id"],
        "rejection_evidence": evidence,
    }


def _tested_rejection_memory(
    lifecycle: dict[str, Any],
    *,
    database_path: str | Path,
    record_limit: int,
) -> dict[str, Any]:
    proposal_id = _require_text(lifecycle.get("proposal_id"), "proposal_id")
    records = search_experiment_records(
        database_path=database_path,
        proposal_id=proposal_id,
        include_fingerprints=True,
        limit=record_limit,
    )
    summary = _summarize_rejected_records(records)

    lifecycle_test_ids = lifecycle.get("test_ids")
    if lifecycle_test_ids is not None and sorted(lifecycle_test_ids) != summary["test_ids"]:
        raise NegativeExperimentMemoryError("lifecycle test IDs disagree with immutable experiment evidence")

    return {
        "memory_version": NEGATIVE_EXPERIMENT_MEMORY_VERSION,
        "classification": TESTED_REJECTION,
        "proposal_id": proposal_id,
        "proposal_status": lifecycle.get("proposal_status"),
        "proposal_decision": lifecycle.get("proposal_decision"),
        "tested": True,
        "negative_experiment_evidence": True,
        "proposal_only_negative": False,
        "promotion_evidence_present": bool(lifecycle.get("promotion_evidence_present")),
        "promotion_state": lifecycle.get("promotion_state"),
        **summary,
        "database_control_authority": False,
        "automatic_champion_promotion_allowed": False,
        "unattended_promotion_allowed": False,
        "automatic_rollback_allowed": False,
        "real_money_execution_allowed": False,
    }


def _proposal_only_negative_memory(lifecycle: dict[str, Any]) -> dict[str, Any]:
    proposal_id = _require_text(lifecycle.get("proposal_id"), "proposal_id")
    status = _require_text(lifecycle.get("proposal_status"), "proposal_status")
    if status not in PROPOSAL_ONLY_NEGATIVE_STATUSES:
        raise NegativeExperimentMemoryError("proposal is not an archived proposal-only negative")
    if lifecycle.get("has_experiment_evidence"):
        raise NegativeExperimentMemoryError("proposal-only negative unexpectedly has experiment evidence")

    return {
        "memory_version": NEGATIVE_EXPERIMENT_MEMORY_VERSION,
        "classification": PROPOSAL_ONLY_NEGATIVE,
        "proposal_id": proposal_id,
        "proposal_status": status,
        "proposal_decision": lifecycle.get("proposal_decision"),
        "tested": False,
        "negative_experiment_evidence": False,
        "proposal_only_negative": True,
        "immutable_experiment_revision_count": 0,
        "unique_test_count": 0,
        "test_ids": [],
        "experiment_decisions": [],
        "lifecycle_statuses": [],
        "source_kinds": [],
        "challenger_configuration_fingerprints": [],
        "unique_configuration_count": 0,
        "latest_record_id": None,
        "latest_test_id": None,
        "rejection_evidence": [],
        "promotion_evidence_present": bool(lifecycle.get("promotion_evidence_present")),
        "promotion_state": lifecycle.get("promotion_state"),
        "database_control_authority": False,
        "automatic_champion_promotion_allowed": False,
        "unattended_promotion_allowed": False,
        "automatic_rollback_allowed": False,
        "real_money_execution_allowed": False,
    }


def search_negative_experiment_memory(
    *,
    database_path: str | Path = EXPERIMENT_DATABASE_PATH,
    proposal_history_path: str | Path = PROPOSAL_HISTORY_PATH,
    promotion_audit_path: str | Path = PROMOTION_AUDIT_PATH,
    classification: str | None = None,
    record_limit: int = 100,
) -> list[dict[str, Any]]:
    record_limit = _validate_limit(record_limit)
    if classification is not None and classification not in NEGATIVE_CLASSIFICATIONS:
        raise NegativeExperimentMemoryError(
            f"classification must be one of {sorted(NEGATIVE_CLASSIFICATIONS)!r}"
        )

    lifecycles = search_proposal_experiment_lifecycles(
        database_path=database_path,
        proposal_history_path=proposal_history_path,
        promotion_audit_path=promotion_audit_path,
        record_limit=record_limit,
    )

    memories: list[dict[str, Any]] = []
    for lifecycle in lifecycles:
        has_experiment = bool(lifecycle.get("has_experiment_evidence"))
        proposal_decision = lifecycle.get("proposal_decision")
        proposal_status = lifecycle.get("proposal_status")

        if proposal_decision == "REJECTED" and has_experiment:
            memory = _tested_rejection_memory(
                lifecycle,
                database_path=database_path,
                record_limit=record_limit,
            )
        elif proposal_status in PROPOSAL_ONLY_NEGATIVE_STATUSES and not has_experiment:
            memory = _proposal_only_negative_memory(lifecycle)
        else:
            continue

        if classification is None or memory["classification"] == classification:
            memories.append(memory)

    memories.sort(key=lambda item: item["proposal_id"])
    return memories


def get_rejected_test_memory(
    test_id: str,
    *,
    database_path: str | Path = EXPERIMENT_DATABASE_PATH,
    record_limit: int = 100,
) -> dict[str, Any] | None:
    test_id = _require_text(test_id, "test_id")
    record_limit = _validate_limit(record_limit)
    records = search_experiment_records(
        database_path=database_path,
        test_id=test_id,
        include_fingerprints=True,
        limit=record_limit,
    )
    if not records:
        return None

    decisions = {record.get("decision") for record in records}
    if decisions != {"REJECTED"}:
        if "REJECTED" in decisions:
            raise NegativeExperimentMemoryError("test has mixed rejected and non-rejected immutable evidence")
        return None

    summary = _summarize_rejected_records(records)
    proposal_ids = sorted({_require_text(record.get("proposal_id"), "proposal_id") for record in records})
    if len(proposal_ids) != 1:
        raise NegativeExperimentMemoryError("test rejection evidence spans multiple proposal IDs")

    return {
        "memory_version": NEGATIVE_EXPERIMENT_MEMORY_VERSION,
        "classification": TESTED_REJECTION,
        "proposal_id": proposal_ids[0],
        "tested": True,
        "negative_experiment_evidence": True,
        **summary,
        "database_control_authority": False,
        "automatic_champion_promotion_allowed": False,
        "unattended_promotion_allowed": False,
        "automatic_rollback_allowed": False,
        "real_money_execution_allowed": False,
    }


def lookup_rejected_configuration_memory(
    configuration_fingerprint: str,
    *,
    database_path: str | Path = EXPERIMENT_DATABASE_PATH,
    record_limit: int = 100,
) -> dict[str, Any]:
    configuration_fingerprint = _require_text(
        configuration_fingerprint,
        "configuration_fingerprint",
    )
    if _SHA256_RE.fullmatch(configuration_fingerprint) is None:
        raise NegativeExperimentMemoryError("configuration_fingerprint must be lowercase SHA-256")
    record_limit = _validate_limit(record_limit)

    records = _all_experiment_records(database_path)
    matched = [
        record
        for record in records
        if _configuration_fingerprint(record) == configuration_fingerprint
    ]
    rejected = [record for record in matched if record.get("decision") == "REJECTED"]
    non_rejected = [record for record in matched if record.get("decision") != "REJECTED"]

    if rejected and non_rejected:
        raise NegativeExperimentMemoryError(
            "configuration has mixed rejected and non-rejected immutable evidence"
        )

    if not rejected:
        return {
            "memory_version": NEGATIVE_EXPERIMENT_MEMORY_VERSION,
            "configuration_fingerprint": configuration_fingerprint,
            "rejected_before": False,
            "immutable_experiment_revision_count": 0,
            "unique_test_count": 0,
            "test_ids": [],
            "proposal_ids": [],
            "rejection_evidence": [],
            "database_control_authority": False,
            "automatic_champion_promotion_allowed": False,
            "unattended_promotion_allowed": False,
            "automatic_rollback_allowed": False,
            "real_money_execution_allowed": False,
        }

    summary = _summarize_rejected_records(
        rejected,
        require_single_proposal=False,
    )
    proposal_ids = sorted({_require_text(record.get("proposal_id"), "proposal_id") for record in rejected})

    return {
        "memory_version": NEGATIVE_EXPERIMENT_MEMORY_VERSION,
        "configuration_fingerprint": configuration_fingerprint,
        "rejected_before": True,
        "proposal_ids": proposal_ids,
        **summary,
        "database_control_authority": False,
        "automatic_champion_promotion_allowed": False,
        "unattended_promotion_allowed": False,
        "automatic_rollback_allowed": False,
        "real_money_execution_allowed": False,
    }


def summarize_negative_experiment_memory(
    *,
    database_path: str | Path = EXPERIMENT_DATABASE_PATH,
    proposal_history_path: str | Path = PROPOSAL_HISTORY_PATH,
    promotion_audit_path: str | Path = PROMOTION_AUDIT_PATH,
    record_limit: int = 100,
) -> dict[str, Any]:
    memories = search_negative_experiment_memory(
        database_path=database_path,
        proposal_history_path=proposal_history_path,
        promotion_audit_path=promotion_audit_path,
        record_limit=record_limit,
    )
    tested = [item for item in memories if item["classification"] == TESTED_REJECTION]
    proposal_only = [item for item in memories if item["classification"] == PROPOSAL_ONLY_NEGATIVE]

    test_ids = sorted({test_id for item in tested for test_id in item["test_ids"]})
    fingerprints = sorted(
        {
            fingerprint
            for item in tested
            for fingerprint in item["challenger_configuration_fingerprints"]
        }
    )

    return {
        "memory_version": NEGATIVE_EXPERIMENT_MEMORY_VERSION,
        "negative_memory_count": len(memories),
        "tested_rejection_count": len(tested),
        "proposal_only_negative_count": len(proposal_only),
        "immutable_rejected_revision_count": sum(
            item["immutable_experiment_revision_count"] for item in tested
        ),
        "unique_rejected_test_count": len(test_ids),
        "rejected_test_ids": test_ids,
        "rejected_configuration_count": len(fingerprints),
        "rejected_configuration_fingerprints": fingerprints,
        "tested_rejection_proposal_ids": [item["proposal_id"] for item in tested],
        "proposal_only_negative_ids": [item["proposal_id"] for item in proposal_only],
        "database_control_authority": False,
        "automatic_champion_promotion_allowed": False,
        "unattended_promotion_allowed": False,
        "automatic_rollback_allowed": False,
        "real_money_execution_allowed": False,
    }
