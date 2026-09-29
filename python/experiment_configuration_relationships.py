from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Mapping

from python.experiment_database import EXPERIMENT_DATABASE_PATH
from python.experiment_database_query import search_experiment_records

CHAMPION_CHALLENGER_RELATIONSHIP_VERSION = "champion_challenger_relationship_v1"
DEFAULT_RELATIONSHIP_LIMIT = 100
DEFAULT_RECORD_LIMIT = 100
DATABASE_CONTROL_AUTHORITY = False
AUTOMATIC_CHAMPION_PROMOTION_ALLOWED = False
AUTOMATIC_ROLLBACK_ALLOWED = False
REAL_MONEY_EXECUTION_ALLOWED = False

class ChampionChallengerRelationshipError(RuntimeError):
    """Raised when historical relationship evidence is invalid."""

def _require_text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ChampionChallengerRelationshipError(f"{field} must be a non-empty string.")
    return value.strip()

def _require_limit(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ChampionChallengerRelationshipError(f"{field} must be an integer.")
    if value < 1 or value > 100:
        raise ChampionChallengerRelationshipError(f"{field} must be between 1 and 100.")
    return value

def _canonical_json(value: Mapping[str, Any]) -> str:
    return json.dumps(dict(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)

def build_champion_challenger_relationship_id(champion_version: str, challenger_version: str) -> str:
    champion = _require_text(champion_version, "champion_version")
    challenger = _require_text(challenger_version, "challenger_version")
    payload = {
        "relationship_version": CHAMPION_CHALLENGER_RELATIONSHIP_VERSION,
        "champion_version": champion,
        "challenger_version": challenger,
    }
    digest = hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()
    return f"relationship_{digest[:32]}"

def _record_sort_key(record: Mapping[str, Any]) -> tuple[str, str, str]:
    completed_at = record.get("completed_at")
    started_at = record.get("started_at")
    imported_at = record.get("source_imported_at")
    record_id = record.get("record_id")
    event_at = completed_at if isinstance(completed_at, str) and completed_at else started_at
    if not isinstance(event_at, str):
        event_at = imported_at if isinstance(imported_at, str) else ""
    return (
        event_at,
        imported_at if isinstance(imported_at, str) else "",
        record_id if isinstance(record_id, str) else "",
    )

def _unique_text(records: list[dict[str, Any]], field: str) -> list[str]:
    values: set[str] = set()
    for record in records:
        value = record.get(field)
        if isinstance(value, str) and value:
            values.add(value)
    return sorted(values)

def _configuration_fingerprints(records: list[dict[str, Any]]) -> list[str]:
    values: set[str] = set()
    for record in records:
        fingerprints = record.get("fingerprints")
        if not isinstance(fingerprints, Mapping):
            raise ChampionChallengerRelationshipError("Relationship evidence is missing integrity fingerprints.")
        value = fingerprints.get("challenger_configuration_fingerprint")
        if not isinstance(value, str) or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
            raise ChampionChallengerRelationshipError("Invalid Challenger configuration fingerprint.")
        values.add(value)
    return sorted(values)

def _summarize_relationship(champion_version: str, challenger_version: str, records: list[dict[str, Any]]) -> dict[str, Any]:
    if not records:
        raise ChampionChallengerRelationshipError("Cannot summarize an empty relationship.")
    champion = _require_text(champion_version, "champion_version")
    challenger = _require_text(challenger_version, "challenger_version")
    for record in records:
        if record.get("champion_version") != champion:
            raise ChampionChallengerRelationshipError("Relationship evidence has a conflicting Champion version.")
        if record.get("challenger_version") != challenger:
            raise ChampionChallengerRelationshipError("Relationship evidence has a conflicting Challenger version.")
        _require_text(record.get("record_id"), "record_id")
        _require_text(record.get("test_id"), "test_id")
    ordered = sorted(records, key=_record_sort_key, reverse=True)
    latest = ordered[0]
    test_ids = _unique_text(ordered, "test_id")
    proposal_ids = _unique_text(ordered, "proposal_id")
    decisions = _unique_text(ordered, "decision")
    lifecycle_statuses = _unique_text(ordered, "lifecycle_status")
    source_kinds = _unique_text(ordered, "source_kind")
    configuration_fingerprints = _configuration_fingerprints(ordered)
    return {
        "relationship_version": CHAMPION_CHALLENGER_RELATIONSHIP_VERSION,
        "relationship_id": build_champion_challenger_relationship_id(champion, challenger),
        "champion_version": champion,
        "challenger_version": challenger,
        "immutable_revision_count": len(ordered),
        "unique_test_count": len(test_ids),
        "unique_proposal_count": len(proposal_ids),
        "unique_configuration_count": len(configuration_fingerprints),
        "test_ids": test_ids,
        "proposal_ids": proposal_ids,
        "decisions": decisions,
        "lifecycle_statuses": lifecycle_statuses,
        "source_kinds": source_kinds,
        "challenger_configuration_fingerprints": configuration_fingerprints,
        "latest_evidence": latest,
        "latest_record_id": latest["record_id"],
        "latest_test_id": latest["test_id"],
        "latest_decision": latest.get("decision"),
        "latest_lifecycle_status": latest.get("lifecycle_status"),
        "revisions": ordered,
        "database_control_authority": False,
        "automatic_champion_promotion_allowed": False,
        "automatic_rollback_allowed": False,
        "real_money_execution_allowed": False,
    }

def get_champion_challenger_relationship(champion_version: str, challenger_version: str, *, database_path: str | Path = EXPERIMENT_DATABASE_PATH, record_limit: int = DEFAULT_RECORD_LIMIT) -> dict[str, Any] | None:
    champion = _require_text(champion_version, "champion_version")
    challenger = _require_text(challenger_version, "challenger_version")
    bounded_record_limit = _require_limit(record_limit, "record_limit")
    records = search_experiment_records(
        database_path=database_path,
        champion_version=champion,
        challenger_version=challenger,
        include_fingerprints=True,
        limit=bounded_record_limit,
    )
    if not records:
        return None
    return _summarize_relationship(champion, challenger, records)

def search_champion_challenger_relationships(*, database_path: str | Path = EXPERIMENT_DATABASE_PATH, champion_version: str | None = None, challenger_version: str | None = None, limit: int = DEFAULT_RELATIONSHIP_LIMIT, record_limit: int = DEFAULT_RECORD_LIMIT) -> list[dict[str, Any]]:
    bounded_limit = _require_limit(limit, "limit")
    bounded_record_limit = _require_limit(record_limit, "record_limit")
    champion = _require_text(champion_version, "champion_version") if champion_version is not None else None
    challenger = _require_text(challenger_version, "challenger_version") if challenger_version is not None else None
    records = search_experiment_records(
        database_path=database_path,
        champion_version=champion,
        challenger_version=challenger,
        include_fingerprints=True,
        limit=bounded_record_limit,
    )
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for record in records:
        record_champion = _require_text(record.get("champion_version"), "champion_version")
        record_challenger = _require_text(record.get("challenger_version"), "challenger_version")
        grouped.setdefault((record_champion, record_challenger), []).append(record)
    result = [_summarize_relationship(pair[0], pair[1], group) for pair, group in grouped.items()]
    result.sort(key=lambda item: (_record_sort_key(item["latest_evidence"]), item["relationship_id"]), reverse=True)
    return result[:bounded_limit]

def summarize_champion_challenger_relationships(*, database_path: str | Path = EXPERIMENT_DATABASE_PATH, record_limit: int = DEFAULT_RECORD_LIMIT) -> dict[str, Any]:
    result = search_champion_challenger_relationships(
        database_path=database_path,
        limit=DEFAULT_RELATIONSHIP_LIMIT,
        record_limit=record_limit,
    )
    return {
        "relationship_version": CHAMPION_CHALLENGER_RELATIONSHIP_VERSION,
        "relationship_count": len(result),
        "champion_versions": sorted({item["champion_version"] for item in result}),
        "challenger_versions": sorted({item["challenger_version"] for item in result}),
        "immutable_revision_count": sum(item["immutable_revision_count"] for item in result),
        "unique_test_ids": sorted({test_id for item in result for test_id in item["test_ids"]}),
        "unique_proposal_ids": sorted({proposal_id for item in result for proposal_id in item["proposal_ids"]}),
        "challenger_configuration_fingerprints": sorted({fp for item in result for fp in item["challenger_configuration_fingerprints"]}),
        "database_control_authority": False,
        "automatic_champion_promotion_allowed": False,
        "automatic_rollback_allowed": False,
        "real_money_execution_allowed": False,
    }
