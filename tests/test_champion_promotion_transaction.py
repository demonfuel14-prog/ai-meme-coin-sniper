from copy import deepcopy
import os

import pytest

import python.champion_config_store as champion_config_store

from python.champion_config_store import (
    build_champion_config,
    build_parameter_fingerprint,
    initialize_champion_config,
    load_champion_config,
)
from python.champion_promotion_contract import (
    PROMOTION_TX_AUTHORIZED,
    PROMOTION_TX_PREPARED,
    PROMOTION_TX_COMMITTING,
    PROMOTION_TX_RECOVERY_REQUIRED,
    PROMOTION_TX_COMPLETED,
)
from python.experiment_contract import (
    DECISION_ACCEPTED,
    PROMOTION_STATUS_PENDING_MANUAL,
    PROPOSAL_STATUS_ACCEPTED_PENDING_PROMOTION,
    TEST_STATUS_DECIDED,
)
from python.manual_promotion import (
    MANUAL_PROMOTION_GATE_VERSION,
)
from python.promotion_request import (
    PROMOTION_REQUEST_STATUS_AUTHORIZED,
    PROMOTION_REQUEST_VERSION,
)
from python.champion_promotion_transaction import (
    PROMOTION_TRANSACTION_EXECUTOR_VERSION,
    PromotionTransactionError,
    execute_atomic_champion_promotion,
)


CHAMPION_PARAMETERS = {
    "score_threshold": 65,
    "stop_loss_pct": 7.5,
    "take_profit_pct": 20.0,
}

CANDIDATE_PARAMETERS = {
    "score_threshold": 70,
    "stop_loss_pct": 7.5,
    "take_profit_pct": 20.0,
}


def _experiment():
    return {
        "test_id": "test_001",
        "proposal_id": "proposal_001",
        "status": TEST_STATUS_DECIDED,
        "decision": DECISION_ACCEPTED,
        "promotion_status": (
            PROMOTION_STATUS_PENDING_MANUAL
        ),
        "champion_version": "strategy_14",
        "challenger_version": (
            "strategy_14_candidate"
        ),
        "champion_parameters": dict(
            CHAMPION_PARAMETERS
        ),
        "challenger_parameters": dict(
            CANDIDATE_PARAMETERS
        ),
        "automatic_promotion_allowed": False,
        "experiment_can_mutate_champion": False,
        "real_money_execution_allowed": False,
    }


def _proposal():
    return {
        "proposal_id": "proposal_001",
        "test_id": "test_001",
        "status": (
            PROPOSAL_STATUS_ACCEPTED_PENDING_PROMOTION
        ),
        "champion_version": "strategy_14",
        "proposed_challenger_version": (
            "strategy_14_candidate"
        ),
        "current_parameters": dict(
            CHAMPION_PARAMETERS
        ),
        "proposed_parameters": {
            "score_threshold": 70,
        },
        "automatic_promotion_allowed": False,
    }


def _request():
    champion = build_champion_config(
        "strategy_14",
        CHAMPION_PARAMETERS,
    )

    return {
        "request_id": (
            "promotion_request_test_001"
        ),
        "request_version": (
            PROMOTION_REQUEST_VERSION
        ),
        "status": (
            PROMOTION_REQUEST_STATUS_AUTHORIZED
        ),
        "test_id": "test_001",
        "proposal_id": "proposal_001",
        "from_champion_version": (
            "strategy_14"
        ),
        "candidate_version": (
            "strategy_14_candidate"
        ),
        "from_parameters": dict(
            CHAMPION_PARAMETERS
        ),
        "candidate_parameters": dict(
            CANDIDATE_PARAMETERS
        ),
        "from_parameters_fingerprint": (
            champion[
                "parameters_fingerprint"
            ]
        ),
        "candidate_parameters_fingerprint": (
            build_parameter_fingerprint(
                CANDIDATE_PARAMETERS
            )
        ),
        "manual_gate_version": (
            MANUAL_PROMOTION_GATE_VERSION
        ),
        "manual_approval_received": True,
        "requires_manual_execution": True,
        "automatic_execution": False,
        "automatic_champion_promotion_allowed": False,
        "unattended_promotion_allowed": False,
        "real_money_execution_allowed": False,
        "automatic_rollback_allowed": False,
        "champion_mutation_performed": False,
        "transaction_executed": False,
        "rollback_executed": False,
    }


def _initialize(path):
    return initialize_champion_config(
        "strategy_14",
        CHAMPION_PARAMETERS,
        path=path,
    )


def _execute(path):
    return execute_atomic_champion_promotion(
        experiment_result=_experiment(),
        proposal=_proposal(),
        promotion_request=_request(),
        champion_path=path,
    )


def test_executor_version_is_frozen():
    assert (
        PROMOTION_TRANSACTION_EXECUTOR_VERSION
        == "champion_promotion_transaction_v1"
    )


def test_successfully_promotes_atomically(
    tmp_path,
):
    path = (
        tmp_path
        / "champion_config.json"
    )

    old = _initialize(path)

    result = _execute(path)

    loaded = load_champion_config(
        path
    )

    assert (
        result["status"]
        == PROMOTION_TX_COMPLETED
    )

    assert (
        result["previous_champion"]
        == old
    )

    assert (
        loaded["champion_version"]
        == "strategy_14_candidate"
    )

    assert (
        loaded["parameters"]
        == CANDIDATE_PARAMETERS
    )

    assert (
        result["new_champion"]
        == loaded
    )


def test_transaction_uses_legal_state_sequence(
    tmp_path,
):
    path = (
        tmp_path
        / "champion_config.json"
    )

    _initialize(path)

    result = _execute(path)

    assert result[
        "state_transitions"
    ] == [
        PROMOTION_TX_AUTHORIZED,
        PROMOTION_TX_PREPARED,
        PROMOTION_TX_COMMITTING,
        PROMOTION_TX_COMPLETED,
    ]


def test_atomic_commit_uses_one_replace(
    tmp_path,
    monkeypatch,
):
    path = (
        tmp_path
        / "champion_config.json"
    )

    _initialize(path)

    replacements = []
    real_replace = os.replace

    def tracking_replace(
        source,
        destination,
    ):
        replacements.append(
            (
                source,
                destination,
            )
        )

        return real_replace(
            source,
            destination,
        )

    monkeypatch.setattr(
        champion_config_store.os,
        "replace",
        tracking_replace,
    )

    _execute(path)

    champion_replacements = [
        replacement
        for replacement in replacements
        if replacement[1] == path
    ]

    assert len(champion_replacements) == 1

    source, destination = (
        champion_replacements[0]
    )

    assert destination == path
    assert source != path
    assert not source.exists()


def test_failed_replace_preserves_old_champion(
    tmp_path,
    monkeypatch,
):
    path = (
        tmp_path
        / "champion_config.json"
    )

    old = _initialize(path)
    original_bytes = path.read_bytes()

    def failing_replace(
        source,
        destination,
    ):
        raise OSError(
            "simulated promotion failure"
        )

    monkeypatch.setattr(
        champion_config_store.os,
        "replace",
        failing_replace,
    )

    with pytest.raises(
        PromotionTransactionError
    ) as exc_info:
        _execute(path)

    assert (
        exc_info.value.status
        == PROMOTION_TX_RECOVERY_REQUIRED
    )

    assert (
        path.read_bytes()
        == original_bytes
    )

    assert (
        load_champion_config(path)
        == old
    )

    assert list(
        tmp_path.glob(
            ".champion_config.json.*.tmp"
        )
    ) == []


def test_stale_champion_blocks_transaction(
    tmp_path,
):
    path = (
        tmp_path
        / "champion_config.json"
    )

    initialize_champion_config(
        "strategy_15",
        {
            "score_threshold": 75,
            "stop_loss_pct": 7.5,
            "take_profit_pct": 20.0,
        },
        path=path,
    )

    original = path.read_bytes()

    with pytest.raises(
        PromotionTransactionError
    ):
        _execute(path)

    assert path.read_bytes() == original

    assert (
        load_champion_config(path)[
            "champion_version"
        ]
        == "strategy_15"
    )


def test_manual_approval_remains_required(
    tmp_path,
):
    path = (
        tmp_path
        / "champion_config.json"
    )

    old = _initialize(path)

    request = _request()

    request[
        "manual_approval_received"
    ] = False

    with pytest.raises(
        PromotionTransactionError
    ):
        execute_atomic_champion_promotion(
            experiment_result=_experiment(),
            proposal=_proposal(),
            promotion_request=request,
            champion_path=path,
        )

    assert (
        load_champion_config(path)
        == old
    )


def test_candidate_fingerprint_mismatch_blocks_write(
    tmp_path,
):
    path = (
        tmp_path
        / "champion_config.json"
    )

    old = _initialize(path)

    request = _request()

    request[
        "candidate_parameters_fingerprint"
    ] = "0" * 64

    with pytest.raises(
        PromotionTransactionError
    ):
        execute_atomic_champion_promotion(
            experiment_result=_experiment(),
            proposal=_proposal(),
            promotion_request=request,
            champion_path=path,
        )

    assert (
        load_champion_config(path)
        == old
    )


def test_inputs_are_not_mutated(
    tmp_path,
):
    path = (
        tmp_path
        / "champion_config.json"
    )

    _initialize(path)

    experiment = _experiment()
    proposal = _proposal()
    request = _request()

    experiment_before = deepcopy(
        experiment
    )
    proposal_before = deepcopy(
        proposal
    )
    request_before = deepcopy(
        request
    )

    execute_atomic_champion_promotion(
        experiment_result=experiment,
        proposal=proposal,
        promotion_request=request,
        champion_path=path,
    )

    assert experiment == experiment_before
    assert proposal == proposal_before
    assert request == request_before


def test_success_flags_only_actual_transaction(
    tmp_path,
):
    path = (
        tmp_path
        / "champion_config.json"
    )

    _initialize(path)

    result = _execute(path)

    assert (
        result[
            "champion_mutation_performed"
        ]
        is True
    )

    assert (
        result["transaction_executed"]
        is True
    )

    assert (
        result["rollback_executed"]
        is False
    )

    assert (
        result[
            "automatic_champion_promotion_allowed"
        ]
        is False
    )

    assert (
        result[
            "unattended_promotion_allowed"
        ]
        is False
    )

    assert (
        result[
            "real_money_execution_allowed"
        ]
        is False
    )

    assert (
        result[
            "automatic_rollback_allowed"
        ]
        is False
    )


def test_compare_and_swap_rejects_changed_baseline(
    tmp_path,
):
    path = (
        tmp_path
        / "champion_config.json"
    )

    old = _initialize(path)

    with pytest.raises(
        champion_config_store.ChampionConfigStoreError
    ):
        champion_config_store.replace_champion_config_atomically(
            expected_champion_version=(
                "strategy_13"
            ),
            expected_parameters_fingerprint=(
                old[
                    "parameters_fingerprint"
                ]
            ),
            champion_version=(
                "strategy_14_candidate"
            ),
            parameters=(
                CANDIDATE_PARAMETERS
            ),
            path=path,
        )

    assert (
        load_champion_config(path)
        == old
    )


def test_compare_and_swap_rejects_wrong_fingerprint(
    tmp_path,
):
    path = (
        tmp_path
        / "champion_config.json"
    )

    old = _initialize(path)

    with pytest.raises(
        champion_config_store.ChampionConfigStoreError
    ):
        champion_config_store.replace_champion_config_atomically(
            expected_champion_version=(
                "strategy_14"
            ),
            expected_parameters_fingerprint=(
                "0" * 64
            ),
            champion_version=(
                "strategy_14_candidate"
            ),
            parameters=(
                CANDIDATE_PARAMETERS
            ),
            path=path,
        )

    assert (
        load_champion_config(path)
        == old
    )

def test_deterministic_target_version_is_committed(
    tmp_path,
):
    from python.champion_config_store import (
        initialize_champion_config,
    )
    from python.champion_promotion_transaction import (
        execute_atomic_champion_promotion,
    )

    champion_path = tmp_path / "champion_config.json"
    audit_path = tmp_path / "promotion_audit_history.json"
    recovery_path = tmp_path / "promotion_recovery_state.json"
    proposal_history_path = (
        tmp_path / "strategy_proposal_history.json"
    )
    challenger_state_path = (
        tmp_path / "challenger_test_state.json"
    )

    request = _request()
    request["target_champion_version"] = "strategy_15"

    initialize_champion_config(
        request["from_champion_version"],
        request["from_parameters"],
        path=champion_path,
    )

    first = execute_atomic_champion_promotion(
        experiment_result=_experiment(),
        proposal=_proposal(),
        promotion_request=request,
        champion_path=champion_path,
        audit_path=audit_path,
        recovery_path=recovery_path,
        proposal_history_path=proposal_history_path,
        challenger_test_state_path=challenger_state_path,
    )

    assert (
        first["new_champion"]["champion_version"]
        == "strategy_15"
    )
    assert (
        first["audit_record"]["to_champion_version"]
        == "strategy_15"
    )
    assert (
        first["audit_record"]["from_champion_version"]
        == "strategy_14"
    )

    # The tested Challenger identity remains unchanged.
    assert request["candidate_version"] == (
        "strategy_14_candidate"
    )

    second = execute_atomic_champion_promotion(
        experiment_result=_experiment(),
        proposal=_proposal(),
        promotion_request=request,
        champion_path=champion_path,
        audit_path=audit_path,
        recovery_path=recovery_path,
        proposal_history_path=proposal_history_path,
        challenger_test_state_path=challenger_state_path,
    )

    assert second["idempotent_replay"] is True
    assert second["transaction_executed"] is False
    assert second["champion_mutation_performed"] is False
    assert (
        second["new_champion"]["champion_version"]
        == "strategy_15"
    )


def test_rollback_snapshot_exists_before_champion_commit(
    tmp_path,
    monkeypatch,
):
    import python.champion_promotion_transaction as transaction_module

    from python.champion_config_store import (
        ChampionConfigStoreError,
        initialize_champion_config,
        load_champion_config,
    )
    from python.champion_promotion_transaction import (
        PromotionTransactionError,
    )
    from python.rollback_snapshot import (
        load_rollback_snapshot_history,
    )

    champion_path = (
        tmp_path / "champion_config.json"
    )
    audit_path = (
        tmp_path / "promotion_audit_history.json"
    )
    recovery_path = (
        tmp_path / "promotion_recovery_state.json"
    )
    proposal_history_path = (
        tmp_path / "strategy_proposal_history.json"
    )
    challenger_state_path = (
        tmp_path / "challenger_test_state.json"
    )
    rollback_path = (
        tmp_path / "rollback_snapshot_history.json"
    )

    request = _request()
    request["target_champion_version"] = (
        "strategy_15"
    )

    initialize_champion_config(
        request["from_champion_version"],
        request["from_parameters"],
        path=champion_path,
    )

    observed = {}

    def fail_after_snapshot(**kwargs):
        history = (
            load_rollback_snapshot_history(
                rollback_path
            )
        )

        assert len(history) == 1
        assert (
            history[0]["source_champion"][
                "champion_version"
            ]
            == "strategy_14"
        )
        assert (
            history[0]["target_champion"][
                "champion_version"
            ]
            == "strategy_15"
        )

        canonical = load_champion_config(
            champion_path
        )

        assert (
            canonical["champion_version"]
            == "strategy_14"
        )

        observed["snapshot_before_commit"] = True

        raise ChampionConfigStoreError(
            "forced commit failure"
        )

    monkeypatch.setattr(
        transaction_module,
        "replace_champion_config_atomically",
        fail_after_snapshot,
    )

    with pytest.raises(
        PromotionTransactionError
    ):
        transaction_module.execute_atomic_champion_promotion(
            experiment_result=_experiment(),
            proposal=_proposal(),
            promotion_request=request,
            champion_path=champion_path,
            audit_path=audit_path,
            recovery_path=recovery_path,
            proposal_history_path=(
                proposal_history_path
            ),
            challenger_test_state_path=(
                challenger_state_path
            ),
            rollback_snapshot_path=(
                rollback_path
            ),
        )

    assert (
        observed["snapshot_before_commit"]
        is True
    )

    canonical = load_champion_config(
        champion_path
    )

    assert (
        canonical["champion_version"]
        == "strategy_14"
    )

    history = (
        load_rollback_snapshot_history(
            rollback_path
        )
    )

    assert len(history) == 1
    assert (
        history[0]["automatic_rollback_allowed"]
        is False
    )
    assert (
        history[0]["rollback_executed"]
        is False
    )


def test_snapshot_failure_blocks_champion_mutation(
    tmp_path,
    monkeypatch,
):
    import python.champion_promotion_transaction as transaction_module

    from python.champion_config_store import (
        initialize_champion_config,
        load_champion_config,
    )
    from python.champion_promotion_contract import (
        PROMOTION_TX_PREPARED,
    )
    from python.champion_promotion_transaction import (
        PromotionTransactionError,
    )
    from python.rollback_snapshot import (
        RollbackSnapshotError,
    )

    champion_path = (
        tmp_path / "champion_config.json"
    )

    request = _request()
    request["target_champion_version"] = (
        "strategy_15"
    )

    initialize_champion_config(
        request["from_champion_version"],
        request["from_parameters"],
        path=champion_path,
    )

    def fail_snapshot(**kwargs):
        raise RollbackSnapshotError(
            "forced snapshot failure"
        )

    monkeypatch.setattr(
        transaction_module,
        "append_pre_promotion_rollback_snapshot",
        fail_snapshot,
    )

    with pytest.raises(
        PromotionTransactionError
    ) as error:
        transaction_module.execute_atomic_champion_promotion(
            experiment_result=_experiment(),
            proposal=_proposal(),
            promotion_request=request,
            champion_path=champion_path,
            audit_path=(
                tmp_path / "audit.json"
            ),
            recovery_path=(
                tmp_path / "recovery.json"
            ),
            proposal_history_path=(
                tmp_path / "proposals.json"
            ),
            challenger_test_state_path=(
                tmp_path / "challenger.json"
            ),
            rollback_snapshot_path=(
                tmp_path / "rollback.json"
            ),
        )

    assert (
        error.value.status
        == PROMOTION_TX_PREPARED
    )

    canonical = load_champion_config(
        champion_path
    )

    assert (
        canonical["champion_version"]
        == "strategy_14"
    )
