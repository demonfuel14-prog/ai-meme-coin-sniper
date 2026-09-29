from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

import pytest

from python.experiment_database import (
    initialize_experiment_database,
    open_experiment_database,
)
from python.experiment_database_fingerprints import (
    EXPERIMENT_DATABASE_FINGERPRINT_VERSION,
    ExperimentDatabaseFingerprintError,
    audit_experiment_database_integrity,
    build_configuration_fingerprint,
    build_parameter_fingerprint,
    verify_experiment_record_integrity,
    verify_source_record_integrity,
)
from python.experiment_database_ingestion import (
    canonical_json,
    ingest_experiment_record,
)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(
            lambda: handle.read(1024 * 1024),
            b"",
        ):
            digest.update(chunk)
    return digest.hexdigest()


def _make_database(tmp_path: Path) -> Path:
    path = tmp_path / "experiment_database.sqlite3"
    initialize_experiment_database(path)
    return path


def _base_kwargs(path: Path) -> dict[str, object]:
    source_payload = {
        "test_id": "challenger_test_20260929_000001",
        "proposal_id": "proposal_20260929_000001",
        "champion_version": "strategy_14",
        "challenger_version": "strategy_14_candidate",
        "status": "EVALUATION_READY",
        "decision": "PENDING",
        "champion_parameters": {
            "score_threshold": 65,
        },
        "challenger_parameters": {
            "score_threshold": 75,
        },
        "execution_model": {
            "version": "execution_v1",
            "default_network_fee_usd": 0.01,
            "default_slippage_pct": 0.5,
        },
        "metrics": {
            "observations": 100,
            "agreements": 80,
            "differences": 20,
        },
    }

    return {
        "database_path": path,
        "source_kind": "experiment_result",
        "source_locator": (
            "challenger_test_results/"
            "challenger_test_20260929_000001_result.json"
        ),
        "source_record_key": (
            "challenger_test_20260929_000001"
        ),
        "source_payload": source_payload,
        "test_id": source_payload["test_id"],
        "proposal_id": source_payload["proposal_id"],
        "champion_version": (
            source_payload["champion_version"]
        ),
        "challenger_version": (
            source_payload["challenger_version"]
        ),
        "lifecycle_status": "EVALUATION_READY",
        "decision": "PENDING",
        "started_at": "2026-09-29T00:00:00+00:00",
        "completed_at": "2026-09-29T01:00:00+00:00",
        "champion_parameters": (
            source_payload["champion_parameters"]
        ),
        "challenger_parameters": (
            source_payload["challenger_parameters"]
        ),
        "execution_model": (
            source_payload["execution_model"]
        ),
        "metrics": source_payload["metrics"],
        "imported_at": "2026-09-29T02:00:00+00:00",
    }


def _ingest_one(path: Path) -> dict[str, object]:
    return ingest_experiment_record(
        **_base_kwargs(path)
    )


def test_parameter_fingerprint_is_deterministic_and_order_independent():
    left = {
        "score_threshold": 75,
        "stop_loss_pct": 0.10,
    }
    right = {
        "stop_loss_pct": 0.10,
        "score_threshold": 75,
    }

    first = build_parameter_fingerprint(left)
    second = build_parameter_fingerprint(right)

    assert first == second
    assert len(first) == 64
    assert first == first.lower()


def test_configuration_fingerprint_changes_with_parameters_or_execution():
    baseline = build_configuration_fingerprint(
        parameters={
            "score_threshold": 75,
        },
        execution_model={
            "version": "execution_v1",
        },
    )

    parameter_change = build_configuration_fingerprint(
        parameters={
            "score_threshold": 80,
        },
        execution_model={
            "version": "execution_v1",
        },
    )

    execution_change = build_configuration_fingerprint(
        parameters={
            "score_threshold": 75,
        },
        execution_model={
            "version": "execution_v2",
        },
    )

    assert baseline != parameter_change
    assert baseline != execution_change
    assert parameter_change != execution_change


def test_source_record_integrity_recomputes_source_provenance(tmp_path):
    path = _make_database(tmp_path)
    ingested = _ingest_one(path)

    result = verify_source_record_integrity(
        database_path=path,
        source_record_id=ingested["source_record_id"],
    )

    assert (
        result["fingerprint_version"]
        == EXPERIMENT_DATABASE_FINGERPRINT_VERSION
    )
    assert result["source_identity_verified"] is True
    assert result["source_payload_verified"] is True
    assert (
        result["source_payload_fingerprint"]
        == ingested["source_hash"]
    )
    assert result["database_mutation_performed"] is False


def test_experiment_integrity_builds_complete_fingerprint_envelope(tmp_path):
    path = _make_database(tmp_path)
    ingested = _ingest_one(path)

    result = verify_experiment_record_integrity(
        database_path=path,
        record_id=ingested["record_id"],
    )

    assert result["source_identity_verified"] is True
    assert result["source_payload_verified"] is True
    assert result["normalized_record_verified"] is True
    assert result["provenance_verified"] is True
    assert len(result["champion_parameters_fingerprint"]) == 64
    assert len(result["challenger_parameters_fingerprint"]) == 64
    assert len(result["challenger_configuration_fingerprint"]) == 64
    assert len(result["normalized_experiment_fingerprint"]) == 64
    assert len(result["provenance_fingerprint"]) == 64
    assert result["database_mutation_performed"] is False


def test_tampered_source_payload_fails_closed(tmp_path):
    path = _make_database(tmp_path)
    ingested = _ingest_one(path)

    connection = sqlite3.connect(path)
    try:
        payload = dict(
            _base_kwargs(path)["source_payload"]
        )
        payload["decision"] = "ACCEPTED"

        connection.execute(
            """
            UPDATE source_records
            SET payload_json = ?
            WHERE source_record_id = ?
            """,
            (
                canonical_json(payload),
                ingested["source_record_id"],
            ),
        )
        connection.commit()
    finally:
        connection.close()

    with pytest.raises(
        ExperimentDatabaseFingerprintError
    ):
        verify_experiment_record_integrity(
            database_path=path,
            record_id=ingested["record_id"],
        )


def test_tampered_source_hash_fails_closed(tmp_path):
    path = _make_database(tmp_path)
    ingested = _ingest_one(path)

    connection = sqlite3.connect(path)
    try:
        connection.execute(
            """
            UPDATE source_records
            SET source_hash = ?
            WHERE source_record_id = ?
            """,
            (
                "0" * 64,
                ingested["source_record_id"],
            ),
        )
        connection.commit()
    finally:
        connection.close()

    with pytest.raises(
        ExperimentDatabaseFingerprintError
    ):
        verify_source_record_integrity(
            database_path=path,
            source_record_id=ingested["source_record_id"],
        )


def test_tampered_normalized_record_fails_closed(tmp_path):
    path = _make_database(tmp_path)
    ingested = _ingest_one(path)

    connection = sqlite3.connect(path)
    try:
        connection.execute(
            """
            UPDATE experiment_records
            SET lifecycle_status = ?
            WHERE record_id = ?
            """,
            (
                "TESTING",
                ingested["record_id"],
            ),
        )
        connection.commit()
    finally:
        connection.close()

    with pytest.raises(
        ExperimentDatabaseFingerprintError
    ):
        verify_experiment_record_integrity(
            database_path=path,
            record_id=ingested["record_id"],
        )


def test_tampered_experiment_payload_binding_fails_closed(tmp_path):
    path = _make_database(tmp_path)
    ingested = _ingest_one(path)

    connection = sqlite3.connect(path)
    try:
        payload = dict(
            _base_kwargs(path)["source_payload"]
        )
        payload["extra_tamper_marker"] = True

        connection.execute(
            """
            UPDATE experiment_records
            SET payload_json = ?
            WHERE record_id = ?
            """,
            (
                canonical_json(payload),
                ingested["record_id"],
            ),
        )
        connection.commit()
    finally:
        connection.close()

    with pytest.raises(
        ExperimentDatabaseFingerprintError
    ):
        verify_experiment_record_integrity(
            database_path=path,
            record_id=ingested["record_id"],
        )


def test_full_integrity_audit_is_read_only_and_complete(tmp_path):
    path = _make_database(tmp_path)
    _ingest_one(path)

    hash_before = _sha256_file(path)

    result = audit_experiment_database_integrity(
        path
    )

    hash_after = _sha256_file(path)

    assert result["source_records_verified"] == 1
    assert result["experiment_records_verified"] == 1
    assert (
        result[
            "unique_normalized_experiment_fingerprints"
        ]
        == 1
    )
    assert (
        result["unique_provenance_fingerprints"]
        == 1
    )
    assert result["database_integrity"] == "ok"
    assert result["foreign_key_violations"] == 0
    assert result["source_histories_modified"] is False
    assert result["champion_mutation_performed"] is False
    assert result["automatic_promotion_performed"] is False
    assert result["automatic_rollback_performed"] is False
    assert result["real_money_execution_performed"] is False
    assert result["database_mutation_performed"] is False
    assert hash_after == hash_before

    connection = open_experiment_database(
        path,
        read_only=True,
    )
    try:
        assert (
            connection.execute(
                """
                SELECT COUNT(*)
                FROM source_records
                """
            ).fetchone()[0]
            == 1
        )
        assert (
            connection.execute(
                """
                SELECT COUNT(*)
                FROM experiment_records
                """
            ).fetchone()[0]
            == 1
        )
    finally:
        connection.close()
