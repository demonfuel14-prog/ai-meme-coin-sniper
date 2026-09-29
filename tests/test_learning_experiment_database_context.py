from __future__ import annotations

import hashlib
from pathlib import Path

import python.execution_simulator as execution_simulator
import python.learning_experiment_database_context as context_module
import python.learning_history as learning_history

from python.learning_experiment_database_context import (
    LEARNING_EXPERIMENT_DATABASE_CONTEXT_VERSION,
    build_learning_experiment_database_context,
)


DATABASE_PATH = Path(
    "python/experiment_database.sqlite3"
)

PARAMETER_ONLY_REJECTED_FINGERPRINT = (
    "abeccd70616c5c1bfd9079b20ec01d53672927635ade290aa12a69af00610bbe"
)

EXECUTION_QUALIFIED_REJECTED_FINGERPRINT = (
    "9d6129b142643b8e0273bbcedefc2799a88dfed866d3d3672cf8ff37183f2108"
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()

    with path.open("rb") as handle:
        for chunk in iter(
            lambda: handle.read(
                1024 * 1024
            ),
            b"",
        ):
            digest.update(chunk)

    return digest.hexdigest()


def _current_parameters() -> dict:
    return {
        "score_threshold": 65,
        "stop_loss_pct": 7.5,
        "take_profit_pct": 20.0,
    }


def test_context_contract_is_read_only_and_non_authoritative():
    result = (
        build_learning_experiment_database_context(
            current_parameters=(
                _current_parameters()
            ),
            execution_model=(
                execution_simulator
                .get_execution_model_config()
            ),
            database_path=DATABASE_PATH,
        )
    )

    assert (
        result["context_version"]
        == LEARNING_EXPERIMENT_DATABASE_CONTEXT_VERSION
    )

    assert (
        result["historical_memory_read_only"]
        is True
    )

    assert (
        result[
            "historical_memory_influenced_decision"
        ]
        is False
    )

    for key in (
        "automatic_rejection_allowed",
        "automatic_acceptance_allowed",
        "champion_mutation_allowed",
        "automatic_champion_promotion_allowed",
        "unattended_promotion_allowed",
        "automatic_rollback_allowed",
        "real_money_execution_allowed",
    ):
        assert result[key] is False


def test_known_rejected_configuration_exposes_both_historical_identities():
    before = _sha256(
        DATABASE_PATH
    )

    result = (
        build_learning_experiment_database_context(
            current_parameters=(
                _current_parameters()
            ),
            proposed_parameters={
                "score_threshold": 75,
            },
            execution_model=(
                execution_simulator
                .get_execution_model_config()
            ),
            database_path=DATABASE_PATH,
        )
    )

    proposed = result[
        "proposed_configuration"
    ]

    assert proposed is not None

    assert (
        proposed[
            "parameter_only_configuration_fingerprint"
        ]
        == PARAMETER_ONLY_REJECTED_FINGERPRINT
    )

    assert (
        proposed[
            "execution_model_configuration_fingerprint"
        ]
        == EXECUTION_QUALIFIED_REJECTED_FINGERPRINT
    )

    assert (
        proposed[
            "configuration_fingerprint"
        ]
        == PARAMETER_ONLY_REJECTED_FINGERPRINT
    )

    assert (
        proposed["status"]
        == "NEGATIVE_HISTORY"
    )

    assert (
        proposed["tested_before"]
        is True
    )

    assert (
        proposed["rejected_before"]
        is True
    )

    assert (
        proposed[
            "history_usable_for_decision"
        ]
        is False
    )

    parameter_only = (
        proposed[
            "identities"
        ][
            "parameter_only"
        ]
    )

    execution_qualified = (
        proposed[
            "identities"
        ][
            "execution_model_qualified"
        ]
    )

    assert (
        parameter_only[
            "tested_before"
        ]
        is True
    )

    assert (
        parameter_only[
            "rejected_before"
        ]
        is True
    )

    assert (
        execution_qualified
        is not None
    )

    assert (
        execution_qualified[
            "tested_before"
        ]
        is True
    )

    assert (
        execution_qualified[
            "rejected_before"
        ]
        is True
    )

    assert (
        result[
            "historical_memory_influenced_decision"
        ]
        is False
    )

    assert (
        _sha256(
            DATABASE_PATH
        )
        == before
    )

    for suffix in (
        "-journal",
        "-wal",
        "-shm",
    ):
        assert not Path(
            str(DATABASE_PATH)
            + suffix
        ).exists()


def test_missing_database_degrades_both_identities_to_unavailable(
    tmp_path,
):
    missing = (
        tmp_path
        / "missing.sqlite3"
    )

    result = (
        build_learning_experiment_database_context(
            current_parameters=(
                _current_parameters()
            ),
            proposed_parameters={
                "score_threshold": 75,
            },
            execution_model=(
                execution_simulator
                .get_execution_model_config()
            ),
            database_path=missing,
        )
    )

    proposed = result[
        "proposed_configuration"
    ]

    assert proposed is not None

    assert (
        proposed["status"]
        == "UNAVAILABLE"
    )

    assert (
        proposed[
            "history_available"
        ]
        is False
    )

    assert (
        proposed["tested_before"]
        is None
    )

    assert (
        proposed["rejected_before"]
        is None
    )

    for identity in (
        proposed[
            "identities"
        ].values()
    ):
        assert identity is not None

        assert (
            identity["status"]
            == "UNAVAILABLE"
        )

        assert (
            identity["tested_before"]
            is None
        )

        assert (
            identity["rejected_before"]
            is None
        )

    assert (
        result[
            "historical_memory_influenced_decision"
        ]
        is False
    )

    assert not missing.exists()


def test_learning_wrapper_preserves_core_result_and_adds_context(
    monkeypatch,
):
    core_result = {
        "status": "PROPOSAL_CREATED",
        "history_recorded": True,
        "history_id": "history_test",
        "proposal": {
            "proposal_id": "proposal_test",
            "proposed_parameters": {
                "score_threshold": 75,
            },
        },
        "proposal_evidence": {
            "ready": True,
        },
        "recovery": {
            "recovered": 0,
        },
    }

    captured = {}

    def fake_core(**kwargs):
        captured[
            "core_kwargs"
        ] = kwargs

        return core_result

    def fake_context(**kwargs):
        captured[
            "context_kwargs"
        ] = kwargs

        return {
            "context_version": (
                LEARNING_EXPERIMENT_DATABASE_CONTEXT_VERSION
            ),
            "historical_memory_read_only": True,
            "historical_memory_influenced_decision": False,
        }

    monkeypatch.setattr(
        learning_history,
        (
            "_evaluate_and_record_learning_without_"
            "experiment_database_context"
        ),
        fake_core,
    )

    monkeypatch.setattr(
        context_module,
        "build_learning_experiment_database_context",
        fake_context,
    )

    monkeypatch.setattr(
        execution_simulator,
        "get_execution_model_config",
        lambda: {
            "version": "execution_v1",
        },
    )

    result = (
        learning_history
        .evaluate_and_record_learning(
            champion_version="strategy_14",
            current_parameters=(
                _current_parameters()
            ),
            paper_summary={
                "closed_trades": [],
            },
            selection_dataset={},
        )
    )

    assert (
        result["status"]
        == core_result["status"]
    )

    assert (
        result["proposal"]
        == core_result["proposal"]
    )

    assert (
        result["history_id"]
        == core_result["history_id"]
    )

    assert (
        "experiment_database_context"
        in result
    )

    assert (
        "experiment_database_context"
        not in core_result
    )

    assert (
        captured[
            "context_kwargs"
        ][
            "proposed_parameters"
        ]
        == {
            "score_threshold": 75,
        }
    )

    assert (
        captured[
            "context_kwargs"
        ][
            "execution_model"
        ]
        == {
            "version": "execution_v1",
        }
    )

    assert (
        captured[
            "context_kwargs"
        ][
            "database_path"
        ]
        == DATABASE_PATH
    )


def test_context_module_contains_no_control_plane_execution_imports():
    source = Path(
        "python/learning_experiment_database_context.py"
    ).read_text(
        encoding="utf-8-sig"
    )

    forbidden = {
        "execute_atomic_champion_promotion",
        "execute_manual_rollback",
        "replace_champion_config_atomically",
        "simulate_execution(",
        "process_scan(",
    }

    for value in forbidden:
        assert value not in source
