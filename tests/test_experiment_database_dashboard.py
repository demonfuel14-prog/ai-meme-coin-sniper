from __future__ import annotations

import hashlib
from pathlib import Path

import dashboard

from python.experiment_database_dashboard import (
    EXPERIMENT_DATABASE_DASHBOARD_CONTROL_AUTHORITY,
    EXPERIMENT_DATABASE_DASHBOARD_READ_ONLY,
    build_experiment_database_dashboard_status,
)


DATABASE_PATH = Path(
    "python/experiment_database.sqlite3"
)


def _sha256(
    path: Path,
) -> str:
    digest = hashlib.sha256()

    with path.open(
        "rb"
    ) as handle:
        for chunk in iter(
            lambda: handle.read(
                1024 * 1024
            ),
            b"",
        ):
            digest.update(
                chunk
            )

    return digest.hexdigest()


def test_experiment_database_dashboard_is_read_only():
    assert (
        EXPERIMENT_DATABASE_DASHBOARD_READ_ONLY
        is True
    )

    assert (
        EXPERIMENT_DATABASE_DASHBOARD_CONTROL_AUTHORITY
        is False
    )

    before = _sha256(
        DATABASE_PATH
    )

    result = (
        build_experiment_database_dashboard_status(
            database_path=DATABASE_PATH,
        )
    )

    after = _sha256(
        DATABASE_PATH
    )

    assert result["available"] is True
    assert result["status"] == "READ_ONLY"

    assert (
        result["validation"][
            "integrity_check"
        ]
        == "ok"
    )

    assert (
        result["validation"][
            "foreign_key_violations"
        ]
        == 0
    )

    assert (
        result["validation"][
            "control_plane_authority"
        ]
        is False
    )

    assert (
        result["experiment_revision_count"]
        >= 1
    )

    assert (
        result["unique_test_count"]
        >= 1
    )

    assert (
        result["source_evidence_sha256"]
    )

    safety = result[
        "safety"
    ]

    assert safety["read_only"] is True

    for key in (
        "control_plane_authority",
        "database_mutation_allowed",
        "champion_mutation_allowed",
        "experiment_acceptance_allowed",
        "experiment_rejection_allowed",
        "automatic_champion_promotion_allowed",
        "unattended_promotion_allowed",
        "automatic_rollback_allowed",
        "real_money_execution_allowed",
    ):
        assert safety[key] is False

    assert before == after

    for suffix in (
        "-journal",
        "-wal",
        "-shm",
    ):
        assert not Path(
            str(DATABASE_PATH)
            + suffix
        ).exists()


def test_dashboard_exposes_historical_configuration_identities():
    result = (
        build_experiment_database_dashboard_status(
            database_path=DATABASE_PATH,
        )
    )

    assert result["available"] is True

    parameter_fingerprints = (
        result[
            "unique_parameter_"
            "configuration_fingerprints"
        ]
    )

    execution_fingerprints = (
        result[
            "unique_execution_"
            "configuration_fingerprints"
        ]
    )

    assert parameter_fingerprints
    assert execution_fingerprints

    assert all(
        isinstance(
            fingerprint,
            str,
        )
        and len(
            fingerprint
        )
        == 64
        for fingerprint
        in parameter_fingerprints
    )

    assert all(
        isinstance(
            fingerprint,
            str,
        )
        and len(
            fingerprint
        )
        == 64
        for fingerprint
        in execution_fingerprints
    )

    recent = result[
        "recent_experiments"
    ]

    assert recent

    assert all(
        "test_id" in row
        and "decision" in row
        and (
            "parameter_only_"
            "configuration_fingerprint"
        )
        in row
        and (
            "execution_model_"
            "configuration_fingerprint"
        )
        in row
        for row in recent
    )


def test_optional_memory_summaries_are_read_only_surfaces():
    result = (
        build_experiment_database_dashboard_status(
            database_path=DATABASE_PATH,
        )
    )

    assert result["available"] is True

    for key in (
        "database_summary",
        "relationship_summary",
        "lifecycle_summary",
        "negative_memory_summary",
    ):
        summary = result[key]

        assert isinstance(
            summary,
            dict,
        )

        assert (
            summary[
                "available"
            ]
            in {
                True,
                False,
            }
        )

        assert (
            "error_type"
            in summary
        )


def test_missing_database_fails_closed_without_creation(
    tmp_path,
):
    missing = (
        tmp_path
        / "missing.sqlite3"
    )

    result = (
        build_experiment_database_dashboard_status(
            database_path=missing,
        )
    )

    assert result["available"] is False
    assert result["status"] == "UNAVAILABLE"
    assert result["recent_experiments"] == []

    assert (
        result["safety"][
            "control_plane_authority"
        ]
        is False
    )

    assert (
        result["safety"][
            "database_mutation_allowed"
        ]
        is False
    )

    assert not missing.exists()


def test_experiment_database_api_is_get_only():
    matching = [
        rule
        for rule
        in dashboard.app.url_map.iter_rules()
        if (
            rule.rule
            == "/api/experiment-database"
        )
    ]

    assert len(
        matching
    ) == 1

    methods = matching[
        0
    ].methods

    assert "GET" in methods
    assert "POST" not in methods
    assert "PUT" not in methods
    assert "PATCH" not in methods
    assert "DELETE" not in methods


def test_experiment_database_api_returns_read_only_status():
    before = _sha256(
        DATABASE_PATH
    )

    client = (
        dashboard.app.test_client()
    )

    response = client.get(
        "/api/experiment-database"
    )

    assert (
        response.status_code
        == 200
    )

    data = response.get_json()

    assert data is not None
    assert data["available"] is True
    assert data["status"] == "READ_ONLY"

    assert (
        data["safety"][
            "control_plane_authority"
        ]
        is False
    )

    assert (
        data["safety"][
            "automatic_champion_promotion_allowed"
        ]
        is False
    )

    assert (
        data["safety"][
            "automatic_rollback_allowed"
        ]
        is False
    )

    assert (
        data["safety"][
            "real_money_execution_allowed"
        ]
        is False
    )

    assert (
        _sha256(
            DATABASE_PATH
        )
        == before
    )


def test_dashboard_html_contains_read_only_experiment_database_panel():
    html = (
        dashboard.DASHBOARD_HTML
    )

    required = (
        "Experiment Database — Historical Memory",
        "experimentDatabaseStatus",
        "experimentDatabaseRevisions",
        "experimentDatabaseTests",
        "experimentDatabaseRejected",
        "experimentDatabaseSourceHash",
        "experimentDatabaseRows",
        "experimentDatabaseRelationshipSummary",
        "experimentDatabaseLifecycleSummary",
        "experimentDatabaseNegativeSummary",
        "/api/experiment-database",
        "updateExperimentDatabaseDashboard",
    )

    for value in required:
        assert value in html

    assert (
        "READ-ONLY HISTORICAL MEMORY"
        in html
    )


def test_experiment_database_panel_has_no_control_buttons():
    html = (
        dashboard.DASHBOARD_HTML
    )

    panel_start = html.index(
        "Experiment Database — Historical Memory"
    )

    panel_end = html.index(
        "🔎 Live Token Scanner",
        panel_start,
    )

    panel = html[
        panel_start:
        panel_end
    ].lower()

    assert "<button" not in panel
    assert "<form" not in panel

    for forbidden in (
        "promote",
        "rollback",
        "accept experiment",
        "reject experiment",
        "execute trade",
    ):
        assert forbidden not in panel


def test_status_module_imports_no_mutation_apis():
    source = Path(
        "python/experiment_database_dashboard.py"
    ).read_text(
        encoding="utf-8-sig"
    )

    forbidden = (
        "execute_atomic_champion_promotion",
        "execute_manual_rollback",
        "replace_champion_config_atomically",
        "recover_experiment_database(",
        "backfill_experiment_history(",
        "initialize_experiment_database(",
        "ingest_experiment",
        "simulate_execution(",
        "process_scan(",
    )

    for value in forbidden:
        assert value not in source
