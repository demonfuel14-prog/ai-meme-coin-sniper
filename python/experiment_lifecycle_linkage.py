from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from python.experiment_database import EXPERIMENT_DATABASE_PATH
from python.experiment_database_query import search_experiment_records
from python.storage_paths import data_path


EXPERIMENT_LIFECYCLE_LINKAGE_VERSION = "experiment_lifecycle_linkage_v1"

STRATEGY_PROPOSAL_HISTORY_PATH = data_path("strategy_proposal_history.json")
PROMOTION_AUDIT_HISTORY_PATH = data_path("promotion_audit_history.json")

DATABASE_CONTROL_AUTHORITY = False
AUTOMATIC_CHAMPION_PROMOTION_ALLOWED = False
UNATTENDED_PROMOTION_ALLOWED = False
AUTOMATIC_ROLLBACK_ALLOWED = False
REAL_MONEY_EXECUTION_ALLOWED = False

_SHA256_HEX_LENGTH = 64


class ExperimentLifecycleLinkageError(RuntimeError):
    """Raised when lifecycle history cannot be linked safely."""


def _require_nonblank_string(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ExperimentLifecycleLinkageError(
            f"{field_name} must be a non-empty string."
        )
    return value


def _canonical_json(value: Any) -> str:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )


def _sha256_payload(value: Any) -> str:
    return hashlib.sha256(_canonical_json(value).encode("utf-8")).hexdigest()


def build_lifecycle_link_id(proposal_id: str) -> str:
    proposal_id = _require_nonblank_string(proposal_id, "proposal_id")
    digest = _sha256_payload(
        {
            "linkage_version": EXPERIMENT_LIFECYCLE_LINKAGE_VERSION,
            "proposal_id": proposal_id,
        }
    )
    return f"lifecycle_{digest[:32]}"


def _load_json_file(path: str | Path, *, required: bool) -> Any:
    resolved = Path(path)
    if not resolved.is_file():
        if required:
            raise ExperimentLifecycleLinkageError(
                f"Required lifecycle source is missing: {resolved}"
            )
        return None

    try:
        with resolved.open("r", encoding="utf-8-sig") as handle:
            return json.load(handle)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ExperimentLifecycleLinkageError(
            f"Could not load lifecycle source: {resolved}"
        ) from exc


def _load_history(path: str | Path, *, required: bool) -> list[dict[str, Any]]:
    payload = _load_json_file(path, required=required)
    if payload is None:
        return []
    if not isinstance(payload, list):
        raise ExperimentLifecycleLinkageError(
            f"Lifecycle history must be a JSON list: {Path(path)}"
        )

    records: list[dict[str, Any]] = []
    for index, item in enumerate(payload):
        if not isinstance(item, Mapping):
            raise ExperimentLifecycleLinkageError(
                f"Lifecycle history item {index} is not an object: {Path(path)}"
            )
        records.append(dict(item))
    return records


def _proposal_index(
    proposal_history_path: str | Path,
) -> dict[str, dict[str, Any]]:
    records = _load_history(proposal_history_path, required=True)
    index: dict[str, dict[str, Any]] = {}

    for record in records:
        proposal_id = _require_nonblank_string(
            record.get("proposal_id"),
            "proposal_id",
        )
        if proposal_id in index:
            raise ExperimentLifecycleLinkageError(
                f"Duplicate proposal_id in authoritative history: {proposal_id}"
            )
        index[proposal_id] = record

    return index


def _promotion_proposal_id(record: Mapping[str, Any]) -> str | None:
    direct = record.get("proposal_id")
    if isinstance(direct, str) and direct.strip():
        return direct

    for container_key in (
        "promotion_request",
        "request",
        "proposal",
        "experiment",
        "source",
    ):
        container = record.get(container_key)
        if isinstance(container, Mapping):
            value = container.get("proposal_id")
            if isinstance(value, str) and value.strip():
                return value
    return None


def _promotion_index(
    promotion_audit_path: str | Path,
) -> dict[str, list[dict[str, Any]]]:
    records = _load_history(promotion_audit_path, required=False)
    index: dict[str, list[dict[str, Any]]] = {}

    for record in records:
        proposal_id = _promotion_proposal_id(record)
        if proposal_id is None:
            raise ExperimentLifecycleLinkageError(
                "Promotion audit record is missing proposal_id provenance."
            )
        index.setdefault(proposal_id, []).append(record)

    for proposal_id in index:
        index[proposal_id].sort(
            key=lambda item: (
                str(
                    item.get("promoted_at")
                    or item.get("completed_at")
                    or item.get("created_at")
                    or item.get("timestamp")
                    or ""
                ),
                _sha256_payload(item),
            )
        )
    return index


def _all_experiment_records(
    database_path: str | Path,
) -> list[dict[str, Any]]:
    # Step 9 search is bounded. Fetch in deterministic proposal groups only after
    # discovering proposal IDs from authoritative proposal history; callers pass
    # exact proposal IDs to _experiment_records_for_proposal.
    return search_experiment_records(
        database_path=database_path,
        include_fingerprints=True,
        limit=100,
    )


def _experiment_records_for_proposal(
    proposal_id: str,
    *,
    database_path: str | Path,
    record_limit: int,
) -> list[dict[str, Any]]:
    if not isinstance(record_limit, int) or isinstance(record_limit, bool) or record_limit < 1:
        raise ExperimentLifecycleLinkageError(
            "record_limit must be a positive integer."
        )

    records = search_experiment_records(
        database_path=database_path,
        proposal_id=proposal_id,
        include_fingerprints=True,
        limit=record_limit,
    )

    if len(records) >= record_limit:
        # A full page is ambiguous because Step 9 has no pagination API.
        raise ExperimentLifecycleLinkageError(
            f"Experiment evidence for {proposal_id} reached record_limit={record_limit}; "
            "refusing a potentially truncated lifecycle view."
        )

    return records


def _record_time(record: Mapping[str, Any]) -> str:
    return str(
        record.get("completed_at")
        or record.get("started_at")
        or record.get("source_imported_at")
        or ""
    )


def _latest_experiment(records: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not records:
        return None
    return max(
        records,
        key=lambda item: (
            _record_time(item),
            str(item.get("record_id") or ""),
        ),
    )


def _latest_promotion(records: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not records:
        return None
    return max(
        records,
        key=lambda item: (
            str(
                item.get("promoted_at")
                or item.get("completed_at")
                or item.get("created_at")
                or item.get("timestamp")
                or ""
            ),
            _sha256_payload(item),
        ),
    )


def _sorted_unique_strings(values: list[Any]) -> list[str]:
    return sorted(
        {
            value
            for value in values
            if isinstance(value, str) and value.strip()
        }
    )


def _validate_proposal_experiment_binding(
    proposal: Mapping[str, Any],
    records: list[dict[str, Any]],
) -> None:
    proposal_id = _require_nonblank_string(
        proposal.get("proposal_id"),
        "proposal_id",
    )
    proposal_test_id = proposal.get("test_id")
    proposal_champion = proposal.get("champion_version")
    proposal_challenger = proposal.get("proposed_challenger_version")

    for record in records:
        if record.get("proposal_id") != proposal_id:
            raise ExperimentLifecycleLinkageError(
                f"Experiment evidence is bound to the wrong proposal: {proposal_id}"
            )

        if (
            isinstance(proposal_test_id, str)
            and proposal_test_id.strip()
            and record.get("test_id") != proposal_test_id
        ):
            raise ExperimentLifecycleLinkageError(
                f"Proposal/experiment test_id mismatch for {proposal_id}."
            )

        if (
            isinstance(proposal_champion, str)
            and proposal_champion.strip()
            and record.get("champion_version") != proposal_champion
        ):
            raise ExperimentLifecycleLinkageError(
                f"Proposal/experiment Champion mismatch for {proposal_id}."
            )

        if (
            isinstance(proposal_challenger, str)
            and proposal_challenger.strip()
            and record.get("challenger_version") != proposal_challenger
        ):
            raise ExperimentLifecycleLinkageError(
                f"Proposal/experiment Challenger mismatch for {proposal_id}."
            )


def _derive_linkage(
    proposal: dict[str, Any],
    experiment_records: list[dict[str, Any]],
    promotion_records: list[dict[str, Any]],
) -> dict[str, Any]:
    proposal_id = _require_nonblank_string(
        proposal.get("proposal_id"),
        "proposal_id",
    )

    _validate_proposal_experiment_binding(proposal, experiment_records)

    latest_experiment = _latest_experiment(experiment_records)
    latest_promotion = _latest_promotion(promotion_records)

    test_ids = _sorted_unique_strings(
        [record.get("test_id") for record in experiment_records]
    )
    decisions = _sorted_unique_strings(
        [record.get("decision") for record in experiment_records]
    )
    statuses = _sorted_unique_strings(
        [record.get("lifecycle_status") for record in experiment_records]
    )
    source_kinds = _sorted_unique_strings(
        [record.get("source_kind") for record in experiment_records]
    )

    config_fingerprints = _sorted_unique_strings(
        [
            (
                record.get("fingerprints") or {}
            ).get("challenger_configuration_fingerprint")
            for record in experiment_records
            if isinstance(record.get("fingerprints"), Mapping)
        ]
    )

    proposal_status = proposal.get("status")
    proposal_decision = proposal.get("decision")

    if (
        experiment_records
        and isinstance(proposal_decision, str)
        and proposal_decision.strip()
        and decisions
        and proposal_decision not in decisions
    ):
        raise ExperimentLifecycleLinkageError(
            f"Proposal decision disagrees with experiment evidence for {proposal_id}."
        )

    promotion_evidence_present = bool(promotion_records)

    return {
        "linkage_version": EXPERIMENT_LIFECYCLE_LINKAGE_VERSION,
        "link_id": build_lifecycle_link_id(proposal_id),
        "proposal_id": proposal_id,
        "proposal_status": proposal_status,
        "proposal_decision": proposal_decision,
        "proposal_created_at": proposal.get("created_at"),
        "proposal_test_id": proposal.get("test_id"),
        "champion_version": proposal.get("champion_version"),
        "challenger_version": proposal.get("proposed_challenger_version"),
        "has_experiment_evidence": bool(experiment_records),
        "immutable_experiment_revision_count": len(experiment_records),
        "unique_test_count": len(test_ids),
        "test_ids": test_ids,
        "experiment_decisions": decisions,
        "experiment_statuses": statuses,
        "experiment_source_kinds": source_kinds,
        "challenger_configuration_fingerprints": config_fingerprints,
        "latest_experiment_record": latest_experiment,
        "promotion_evidence_present": promotion_evidence_present,
        "promotion_record_count": len(promotion_records),
        "latest_promotion_record": latest_promotion,
        "promotion_state": (
            "EVIDENCE_PRESENT"
            if promotion_evidence_present
            else "NO_PROMOTION_EVIDENCE"
        ),
        "proposal_record": dict(proposal),
        "experiment_records": list(experiment_records),
        "promotion_records": list(promotion_records),
        "database_control_authority": DATABASE_CONTROL_AUTHORITY,
        "automatic_champion_promotion_allowed": AUTOMATIC_CHAMPION_PROMOTION_ALLOWED,
        "unattended_promotion_allowed": UNATTENDED_PROMOTION_ALLOWED,
        "automatic_rollback_allowed": AUTOMATIC_ROLLBACK_ALLOWED,
        "real_money_execution_allowed": REAL_MONEY_EXECUTION_ALLOWED,
    }


def get_proposal_experiment_lifecycle(
    proposal_id: str,
    *,
    database_path: str | Path = EXPERIMENT_DATABASE_PATH,
    proposal_history_path: str | Path = STRATEGY_PROPOSAL_HISTORY_PATH,
    promotion_audit_path: str | Path = PROMOTION_AUDIT_HISTORY_PATH,
    record_limit: int = 100,
) -> dict[str, Any] | None:
    proposal_id = _require_nonblank_string(proposal_id, "proposal_id")
    proposals = _proposal_index(proposal_history_path)
    proposal = proposals.get(proposal_id)
    if proposal is None:
        return None

    experiments = _experiment_records_for_proposal(
        proposal_id,
        database_path=database_path,
        record_limit=record_limit,
    )
    promotions = _promotion_index(promotion_audit_path).get(proposal_id, [])

    return _derive_linkage(proposal, experiments, promotions)


def search_proposal_experiment_lifecycles(
    *,
    database_path: str | Path = EXPERIMENT_DATABASE_PATH,
    proposal_history_path: str | Path = STRATEGY_PROPOSAL_HISTORY_PATH,
    promotion_audit_path: str | Path = PROMOTION_AUDIT_HISTORY_PATH,
    proposal_status: str | None = None,
    proposal_decision: str | None = None,
    has_experiment_evidence: bool | None = None,
    promotion_evidence_present: bool | None = None,
    record_limit: int = 100,
) -> list[dict[str, Any]]:
    if proposal_status is not None:
        proposal_status = _require_nonblank_string(proposal_status, "proposal_status")
    if proposal_decision is not None:
        proposal_decision = _require_nonblank_string(proposal_decision, "proposal_decision")
    if has_experiment_evidence is not None and not isinstance(has_experiment_evidence, bool):
        raise ExperimentLifecycleLinkageError(
            "has_experiment_evidence must be bool or None."
        )
    if promotion_evidence_present is not None and not isinstance(
        promotion_evidence_present, bool
    ):
        raise ExperimentLifecycleLinkageError(
            "promotion_evidence_present must be bool or None."
        )

    proposals = _proposal_index(proposal_history_path)
    promotions = _promotion_index(promotion_audit_path)

    results: list[dict[str, Any]] = []

    for proposal_id in sorted(proposals):
        proposal = proposals[proposal_id]

        if proposal_status is not None and proposal.get("status") != proposal_status:
            continue
        if proposal_decision is not None and proposal.get("decision") != proposal_decision:
            continue

        experiments = _experiment_records_for_proposal(
            proposal_id,
            database_path=database_path,
            record_limit=record_limit,
        )
        linkage = _derive_linkage(
            proposal,
            experiments,
            promotions.get(proposal_id, []),
        )

        if (
            has_experiment_evidence is not None
            and linkage["has_experiment_evidence"] is not has_experiment_evidence
        ):
            continue
        if (
            promotion_evidence_present is not None
            and linkage["promotion_evidence_present"] is not promotion_evidence_present
        ):
            continue

        results.append(linkage)

    results.sort(
        key=lambda item: (
            str(item.get("proposal_created_at") or ""),
            item["proposal_id"],
        )
    )
    return results


def summarize_proposal_experiment_lifecycles(
    *,
    database_path: str | Path = EXPERIMENT_DATABASE_PATH,
    proposal_history_path: str | Path = STRATEGY_PROPOSAL_HISTORY_PATH,
    promotion_audit_path: str | Path = PROMOTION_AUDIT_HISTORY_PATH,
    record_limit: int = 100,
) -> dict[str, Any]:
    records = search_proposal_experiment_lifecycles(
        database_path=database_path,
        proposal_history_path=proposal_history_path,
        promotion_audit_path=promotion_audit_path,
        record_limit=record_limit,
    )

    return {
        "linkage_version": EXPERIMENT_LIFECYCLE_LINKAGE_VERSION,
        "proposal_count": len(records),
        "proposals_with_experiment_evidence": sum(
            bool(record["has_experiment_evidence"]) for record in records
        ),
        "proposals_without_experiment_evidence": sum(
            not bool(record["has_experiment_evidence"]) for record in records
        ),
        "proposals_with_promotion_evidence": sum(
            bool(record["promotion_evidence_present"]) for record in records
        ),
        "immutable_experiment_revision_count": sum(
            int(record["immutable_experiment_revision_count"]) for record in records
        ),
        "unique_test_ids": sorted(
            {
                test_id
                for record in records
                for test_id in record["test_ids"]
            }
        ),
        "proposal_statuses": _sorted_unique_strings(
            [record.get("proposal_status") for record in records]
        ),
        "proposal_decisions": _sorted_unique_strings(
            [record.get("proposal_decision") for record in records]
        ),
        "experiment_decisions": _sorted_unique_strings(
            [
                decision
                for record in records
                for decision in record["experiment_decisions"]
            ]
        ),
        "database_control_authority": DATABASE_CONTROL_AUTHORITY,
        "automatic_champion_promotion_allowed": AUTOMATIC_CHAMPION_PROMOTION_ALLOWED,
        "unattended_promotion_allowed": UNATTENDED_PROMOTION_ALLOWED,
        "automatic_rollback_allowed": AUTOMATIC_ROLLBACK_ALLOWED,
        "real_money_execution_allowed": REAL_MONEY_EXECUTION_ALLOWED,
    }
