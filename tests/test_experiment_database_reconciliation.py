from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

import python.experiment_database_reconciliation as reconciliation
from python.experiment_database import (
    initialize_experiment_database,
)


def source_row(
    identity: str,
    *,
    source_hash: str = "a" * 64,
) -> dict:
    return {
        "source_record_id":
            identity,
        "source_kind":
            "completed_experiment",
        "source_locator":
            "experiment_history.json",
        "source_record_key":
            "test_1",
        "source_hash":
            source_hash,
        "payload_json":
            "{}",
    }


def experiment_row(
    identity: str,
    *,
    decision: str = "REJECTED",
) -> dict:
    return {
        "record_id":
            identity,
        "test_id":
            "test_1",
        "proposal_id":
            "proposal_1",
        "champion_version":
            "strategy_14",
        "challenger_version":
            "strategy_14_candidate",
        "lifecycle_status":
            "DECIDED",
        "decision":
            decision,
        "started_at":
            "2026-09-01T00:00:00+00:00",
        "completed_at":
            "2026-09-01T01:00:00+00:00",
        "champion_parameters_json":
            "{}",
        "challenger_parameters_json":
            "{}",
        "execution_model_json":
            "{}",
        "metrics_json":
            "{}",
        "source_record_id":
            "source_1",
        "payload_json":
            "{}",
    }


def fixed_manifest() -> dict:
    return {
        "recovery_version":
            "experiment_database_recovery_v1",
        "source_count":
            1,
        "sources":
            [
                {
                    "source_locator":
                        "experiment_history.json",
                    "size_bytes":
                        3,
                    "sha256":
                        "b" * 64,
                }
            ],
        "fingerprint":
            "c" * 64,
    }


def test_classification_exact_match():
    current = [
        source_row(
            "source_1"
        )
    ]

    result = (
        reconciliation
        ._classify_rows(
            current,
            list(current),
            identity_field=
                "source_record_id",
        )
    )

    assert result[
        "clean"
    ] is True

    assert result[
        "match_count"
    ] == 1

    assert result[
        "missing_count"
    ] == 0

    assert result[
        "extra_count"
    ] == 0

    assert result[
        "drifted_count"
    ] == 0


def test_classification_missing_and_extra():
    result = (
        reconciliation
        ._classify_rows(
            [
                source_row(
                    "extra"
                )
            ],
            [
                source_row(
                    "missing"
                )
            ],
            identity_field=
                "source_record_id",
        )
    )

    assert result[
        "clean"
    ] is False

    assert result[
        "missing"
    ] == [
        "missing"
    ]

    assert result[
        "extra"
    ] == [
        "extra"
    ]


def test_classification_drifted_same_identity():
    result = (
        reconciliation
        ._classify_rows(
            [
                source_row(
                    "source_1",
                    source_hash=
                        "a" * 64,
                )
            ],
            [
                source_row(
                    "source_1",
                    source_hash=
                        "b" * 64,
                )
            ],
            identity_field=
                "source_record_id",
        )
    )

    assert result[
        "clean"
    ] is False

    assert result[
        "drifted_count"
    ] == 1

    assert (
        result[
            "drifted"
        ][0]["identity"]
        == "source_1"
    )

    assert (
        result[
            "drifted"
        ][0][
            "current_fingerprint"
        ]
        != result[
            "drifted"
        ][0][
            "authoritative_fingerprint"
        ]
    )


def test_duplicate_identity_fails_closed():
    row = source_row(
        "source_1"
    )

    with pytest.raises(
        reconciliation
        .ExperimentDatabaseReconciliationError,
        match=(
            "duplicate reconciliation identity"
        ),
    ):
        reconciliation._classify_rows(
            [
                row,
                dict(row),
            ],
            [],
            identity_field=
                "source_record_id",
        )


def test_evidence_fingerprint_is_order_stable():
    first = {
        "source_records":
            [
                source_row(
                    "source_1"
                ),
                source_row(
                    "source_2"
                ),
            ],
        "experiment_records":
            [
                experiment_row(
                    "record_1"
                ),
                experiment_row(
                    "record_2"
                ),
            ],
    }

    second = {
        "source_records":
            list(
                reversed(
                    first[
                        "source_records"
                    ]
                )
            ),
        "experiment_records":
            list(
                reversed(
                    first[
                        "experiment_records"
                    ]
                )
            ),
    }

    # Reconciliation readers sort by immutable identity.
    first[
        "source_records"
    ].sort(
        key=lambda item:
            item[
                "source_record_id"
            ]
    )

    first[
        "experiment_records"
    ].sort(
        key=lambda item:
            item[
                "record_id"
            ]
    )

    second[
        "source_records"
    ].sort(
        key=lambda item:
            item[
                "source_record_id"
            ]
    )

    second[
        "experiment_records"
    ].sort(
        key=lambda item:
            item[
                "record_id"
            ]
    )

    assert (
        reconciliation
        ._build_evidence_identity(
            first
        )
        == reconciliation
        ._build_evidence_identity(
            second
        )
    )


def test_out_of_scope_history_is_explicit(
    tmp_path,
):
    history = (
        tmp_path
        / "proposal_history.json"
    )

    history.write_text(
        json.dumps(
            [
                {
                    "proposal_id":
                        "proposal_1"
                },
                {
                    "proposal_id":
                        "proposal_2"
                },
            ]
        ),
        encoding="utf-8",
    )

    before = (
        history.read_bytes()
    )

    result = (
        reconciliation
        ._inspect_out_of_scope_history(
            "proposal_history",
            history,
        )
    )

    assert (
        result[
            "classification"
        ]
        == reconciliation.OUT_OF_SCOPE
    )

    assert (
        result[
            "record_count"
        ]
        == 2
    )

    assert (
        history.read_bytes()
        == before
    )


def test_absent_out_of_scope_history_is_not_corruption(
    tmp_path,
):
    result = (
        reconciliation
        ._inspect_out_of_scope_history(
            "promotion_audit",
            (
                tmp_path
                / "absent.json"
            ),
        )
    )

    assert (
        result[
            "classification"
        ]
        == reconciliation.ABSENT
    )

    assert (
        result[
            "record_count"
        ]
        == 0
    )


def test_invalid_out_of_scope_history_fails_closed(
    tmp_path,
):
    history = (
        tmp_path
        / "invalid.json"
    )

    history.write_text(
        "{broken",
        encoding="utf-8",
    )

    with pytest.raises(
        reconciliation
        .ExperimentDatabaseReconciliationError,
        match="not valid JSON",
    ):
        reconciliation._inspect_out_of_scope_history(
            "proposal_history",
            history,
        )


def test_clean_reconciliation_is_read_only(
    tmp_path,
    monkeypatch,
):
    database = (
        tmp_path
        / "database.sqlite3"
    )

    initialize_experiment_database(
        database
    )

    sources = (
        tmp_path
        / "sources"
    )

    sources.mkdir()

    before = (
        database.read_bytes()
    )

    monkeypatch.setattr(
        reconciliation,
        "build_authoritative_source_manifest",
        lambda source_data_dir:
            fixed_manifest(),
    )

    def rebuild(
        *,
        source_data_dir,
        database_path,
    ):
        shutil.copy2(
            database,
            database_path,
        )

        return {
            "backfill_version":
                "experiment_database_backfill_v1"
        }

    monkeypatch.setattr(
        reconciliation,
        "_build_authoritative_rebuild",
        rebuild,
    )

    result = (
        reconciliation
        .reconcile_experiment_database(
            database_path=database,
            source_data_dir=sources,
        )
    )

    assert (
        result[
            "reconciliation_clean"
        ]
        is True
    )

    assert (
        result[
            "evidence_fingerprints_match"
        ]
        is True
    )

    assert (
        result[
            "automatic_repair_performed"
        ]
        is False
    )

    assert (
        database.read_bytes()
        == before
    )


def test_drift_is_reported_but_not_repaired(
    tmp_path,
    monkeypatch,
):
    database = (
        tmp_path
        / "database.sqlite3"
    )

    initialize_experiment_database(
        database
    )

    sources = (
        tmp_path
        / "sources"
    )

    sources.mkdir()

    before = (
        database.read_bytes()
    )

    monkeypatch.setattr(
        reconciliation,
        "build_authoritative_source_manifest",
        lambda source_data_dir:
            fixed_manifest(),
    )

    def rebuild(
        *,
        source_data_dir,
        database_path,
    ):
        shutil.copy2(
            database,
            database_path,
        )

        return {
            "backfill_version":
                "experiment_database_backfill_v1"
        }

    monkeypatch.setattr(
        reconciliation,
        "_build_authoritative_rebuild",
        rebuild,
    )

    calls = {
        "count": 0
    }

    def rows(path):
        calls[
            "count"
        ] += 1

        if calls[
            "count"
        ] == 1:
            return {
                "source_records":
                    [
                        source_row(
                            "source_1",
                            source_hash=
                                "a" * 64,
                        )
                    ],
                "experiment_records":
                    [],
            }

        return {
            "source_records":
                [
                    source_row(
                        "source_1",
                        source_hash=
                            "b" * 64,
                    )
                ],
            "experiment_records":
                [],
        }

    monkeypatch.setattr(
        reconciliation,
        "_read_reconciliation_rows",
        rows,
    )

    result = (
        reconciliation
        .reconcile_experiment_database(
            database_path=database,
            source_data_dir=sources,
        )
    )

    assert (
        result[
            "reconciliation_clean"
        ]
        is False
    )

    assert (
        result[
            "source_records"
        ][
            "drifted_count"
        ]
        == 1
    )

    assert (
        result[
            "automatic_repair_performed"
        ]
        is False
    )

    assert (
        database.read_bytes()
        == before
    )


def test_authoritative_manifest_change_fails_closed(
    tmp_path,
    monkeypatch,
):
    database = (
        tmp_path
        / "database.sqlite3"
    )

    initialize_experiment_database(
        database
    )

    sources = (
        tmp_path
        / "sources"
    )

    sources.mkdir()

    manifests = [
        fixed_manifest(),
        {
            **fixed_manifest(),
            "fingerprint":
                "d" * 64,
        },
    ]

    def manifest(
        source_data_dir,
    ):
        return manifests.pop(
            0
        )

    monkeypatch.setattr(
        reconciliation,
        "build_authoritative_source_manifest",
        manifest,
    )

    def rebuild(
        *,
        source_data_dir,
        database_path,
    ):
        shutil.copy2(
            database,
            database_path,
        )

        return {
            "backfill_version":
                "experiment_database_backfill_v1"
        }

    monkeypatch.setattr(
        reconciliation,
        "_build_authoritative_rebuild",
        rebuild,
    )

    with pytest.raises(
        reconciliation
        .ExperimentDatabaseReconciliationError,
        match=(
            "authoritative indexed histories changed"
        ),
    ):
        reconciliation.reconcile_experiment_database(
            database_path=database,
            source_data_dir=sources,
        )


def test_summary_preserves_reconciliation_counts():
    report = {
        "reconciliation_version":
            reconciliation
            .EXPERIMENT_DATABASE_RECONCILIATION_VERSION,
        "reconciliation_clean":
            True,
        "evidence_fingerprints_match":
            True,
        "source_records":
            {
                "match_count": 5,
                "missing_count": 0,
                "extra_count": 0,
                "drifted_count": 0,
            },
        "experiment_records":
            {
                "match_count": 5,
                "missing_count": 0,
                "extra_count": 0,
                "drifted_count": 0,
            },
        "out_of_scope_histories":
            [
                {
                    "history_kind":
                        "proposal_history",
                    "classification":
                        reconciliation.OUT_OF_SCOPE,
                },
                {
                    "history_kind":
                        "promotion_audit",
                    "classification":
                        reconciliation.ABSENT,
                },
            ],
    }

    summary = (
        reconciliation
        .summarize_experiment_database_reconciliation(
            report
        )
    )

    assert (
        summary[
            "reconciliation_clean"
        ]
        is True
    )

    assert (
        summary[
            "source_match_count"
        ]
        == 5
    )

    assert (
        summary[
            "experiment_match_count"
        ]
        == 5
    )

    assert (
        summary[
            "out_of_scope_classifications"
        ][
            "proposal_history"
        ]
        == reconciliation.OUT_OF_SCOPE
    )

    assert (
        summary[
            "out_of_scope_classifications"
        ][
            "promotion_audit"
        ]
        == reconciliation.ABSENT
    )


def test_reconciliation_has_no_control_authority():
    assert (
        reconciliation
        .AUTOMATIC_REPAIR_ALLOWED
        is False
    )

    assert (
        reconciliation
        .DATABASE_CONTROL_AUTHORITY
        is False
    )

    assert (
        reconciliation
        .AUTOMATIC_CHAMPION_PROMOTION_ALLOWED
        is False
    )

    assert (
        reconciliation
        .UNATTENDED_PROMOTION_ALLOWED
        is False
    )

    assert (
        reconciliation
        .AUTOMATIC_ROLLBACK_ALLOWED
        is False
    )

    assert (
        reconciliation
        .REAL_MONEY_EXECUTION_ALLOWED
        is False
    )