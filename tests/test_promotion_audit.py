from copy import deepcopy
import json
import os

import pytest

import python.promotion_audit as promotion_audit
import python.champion_promotion_transaction as promotion_transaction

from python.champion_config_store import (
    build_champion_config,
    build_parameter_fingerprint,
    initialize_champion_config,
    load_champion_config,
)
from python.champion_promotion_contract import (
    PROMOTION_TX_COMPLETED,
    PROMOTION_TX_RECOVERY_REQUIRED,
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
from python.promotion_audit import (
    PROMOTION_AUDIT_GENESIS_HASH,
    PROMOTION_AUDIT_VERSION,
    PromotionAuditError,
    append_promotion_audit_record,
    load_promotion_audit_history,
)
from python.champion_promotion_transaction import (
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

NEXT_PARAMETERS = {
    "score_threshold": 75,
    "stop_loss_pct": 7.5,
    "take_profit_pct": 20.0,
}


def _champion(
    version="strategy_14",
    parameters=None,
):
    return build_champion_config(
        version,
        (
            CHAMPION_PARAMETERS
            if parameters is None
            else parameters
        ),
    )


def _request(
    *,
    request_id=(
        "promotion_request_test_001"
    ),
    from_version="strategy_14",
    to_version="strategy_14_candidate",
    from_parameters=None,
    to_parameters=None,
):
    source_parameters = (
        CHAMPION_PARAMETERS
        if from_parameters is None
        else from_parameters
    )

    target_parameters = (
        CANDIDATE_PARAMETERS
        if to_parameters is None
        else to_parameters
    )

    return {
        "request_id": request_id,
        "request_version": (
            PROMOTION_REQUEST_VERSION
        ),
        "status": (
            PROMOTION_REQUEST_STATUS_AUTHORIZED
        ),
        "test_id": "test_001",
        "proposal_id": "proposal_001",
        "from_champion_version": (
            from_version
        ),
        "candidate_version": (
            to_version
        ),
        "from_parameters": dict(
            source_parameters
        ),
        "candidate_parameters": dict(
            target_parameters
        ),
        "from_parameters_fingerprint": (
            build_parameter_fingerprint(
                source_parameters
            )
        ),
        "candidate_parameters_fingerprint": (
            build_parameter_fingerprint(
                target_parameters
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


def _experiment():
    return {
        "test_id": "test_001",
        "proposal_id": "proposal_001",
        "status": TEST_STATUS_DECIDED,
        "decision": DECISION_ACCEPTED,
        "promotion_status": (
            PROMOTION_STATUS_PENDING_MANUAL
        ),
        "champion_version": (
            "strategy_14"
        ),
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
        "champion_version": (
            "strategy_14"
        ),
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


def _append(
    path,
    *,
    recorded_at=(
        "2026-09-29T12:00:00+00:00"
    ),
):
    return append_promotion_audit_record(
        previous_champion=_champion(),
        new_champion=_champion(
            "strategy_14_candidate",
            CANDIDATE_PARAMETERS,
        ),
        promotion_request=_request(),
        path=path,
        recorded_at=recorded_at,
    )


def test_audit_version_is_frozen():
    assert (
        PROMOTION_AUDIT_VERSION
        == "promotion_audit_v1"
    )


def test_first_record_is_hash_chained_to_genesis(
    tmp_path,
):
    path = (
        tmp_path
        / "promotion_audit_history.json"
    )

    record = _append(
        path
    )

    history = (
        load_promotion_audit_history(
            path
        )
    )

    assert history == [
        record
    ]

    assert (
        record[
            "previous_record_hash"
        ]
        == PROMOTION_AUDIT_GENESIS_HASH
    )

    assert (
        len(
            record[
                "record_hash"
            ]
        )
        == 64
    )

    assert (
        record[
            "transaction_status"
        ]
        == PROMOTION_TX_COMPLETED
    )


def test_second_record_links_to_first(
    tmp_path,
):
    path = (
        tmp_path
        / "promotion_audit_history.json"
    )

    first = _append(
        path
    )

    second = (
        append_promotion_audit_record(
            previous_champion=_champion(
                "strategy_14_candidate",
                CANDIDATE_PARAMETERS,
            ),
            new_champion=_champion(
                "strategy_15",
                NEXT_PARAMETERS,
            ),
            promotion_request=_request(
                request_id=(
                    "promotion_request_test_002"
                ),
                from_version=(
                    "strategy_14_candidate"
                ),
                to_version=(
                    "strategy_15"
                ),
                from_parameters=(
                    CANDIDATE_PARAMETERS
                ),
                to_parameters=(
                    NEXT_PARAMETERS
                ),
            ),
            path=path,
            recorded_at=(
                "2026-09-29T13:00:00+00:00"
            ),
        )
    )

    assert (
        second[
            "previous_record_hash"
        ]
        == first[
            "record_hash"
        ]
    )

    assert (
        len(
            load_promotion_audit_history(
                path
            )
        )
        == 2
    )


def test_tampered_history_fails_closed(
    tmp_path,
):
    path = (
        tmp_path
        / "promotion_audit_history.json"
    )

    _append(
        path
    )

    raw = json.loads(
        path.read_text(
            encoding="utf-8"
        )
    )

    raw[0][
        "to_parameters"
    ][
        "score_threshold"
    ] = 99

    path.write_text(
        json.dumps(
            raw,
            indent=2,
        ),
        encoding="utf-8",
    )

    with pytest.raises(
        PromotionAuditError
    ):
        load_promotion_audit_history(
            path
        )


def test_duplicate_event_is_rejected_without_rewrite(
    tmp_path,
):
    path = (
        tmp_path
        / "promotion_audit_history.json"
    )

    _append(
        path
    )

    original = (
        path.read_bytes()
    )

    with pytest.raises(
        PromotionAuditError
    ):
        _append(
            path,
            recorded_at=(
                "2026-09-29T13:00:00+00:00"
            ),
        )

    assert (
        path.read_bytes()
        == original
    )


def test_audit_write_uses_atomic_replace(
    tmp_path,
    monkeypatch,
):
    path = (
        tmp_path
        / "promotion_audit_history.json"
    )

    replacements = []

    real_replace = (
        os.replace
    )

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
        promotion_audit.os,
        "replace",
        tracking_replace,
    )

    _append(
        path
    )

    assert (
        len(replacements)
        == 1
    )

    source, destination = (
        replacements[0]
    )

    assert destination == path
    assert source != path
    assert not source.exists()


def test_failed_audit_replace_preserves_old_history(
    tmp_path,
    monkeypatch,
):
    path = (
        tmp_path
        / "promotion_audit_history.json"
    )

    _append(
        path
    )

    original = (
        path.read_bytes()
    )

    def failing_replace(
        source,
        destination,
    ):
        raise OSError(
            "simulated audit replace failure"
        )

    monkeypatch.setattr(
        promotion_audit.os,
        "replace",
        failing_replace,
    )

    with pytest.raises(
        PromotionAuditError
    ):
        append_promotion_audit_record(
            previous_champion=_champion(
                "strategy_14_candidate",
                CANDIDATE_PARAMETERS,
            ),
            new_champion=_champion(
                "strategy_15",
                NEXT_PARAMETERS,
            ),
            promotion_request=_request(
                request_id=(
                    "promotion_request_test_002"
                ),
                from_version=(
                    "strategy_14_candidate"
                ),
                to_version="strategy_15",
                from_parameters=(
                    CANDIDATE_PARAMETERS
                ),
                to_parameters=(
                    NEXT_PARAMETERS
                ),
            ),
            path=path,
            recorded_at=(
                "2026-09-29T13:00:00+00:00"
            ),
        )

    assert (
        path.read_bytes()
        == original
    )

    assert list(
        tmp_path.glob(
            ".promotion_audit_history.json.*.tmp"
        )
    ) == []


def test_successful_transaction_writes_audit(
    tmp_path,
):
    champion_path = (
        tmp_path
        / "champion_config.json"
    )

    audit_path = (
        tmp_path
        / "promotion_audit_history.json"
    )

    initialize_champion_config(
        "strategy_14",
        CHAMPION_PARAMETERS,
        path=champion_path,
    )

    result = (
        execute_atomic_champion_promotion(
            experiment_result=(
                _experiment()
            ),
            proposal=_proposal(),
            promotion_request=_request(),
            champion_path=(
                champion_path
            ),
            audit_path=(
                audit_path
            ),
        )
    )

    history = (
        load_promotion_audit_history(
            audit_path
        )
    )

    assert (
        result[
            "audit_recorded"
        ]
        is True
    )

    assert (
        result[
            "audit_record"
        ]
        == history[0]
    )

    assert (
        history[0][
            "request_id"
        ]
        == "promotion_request_test_001"
    )

    assert (
        history[0][
            "from_champion_version"
        ]
        == "strategy_14"
    )

    assert (
        history[0][
            "to_champion_version"
        ]
        == "strategy_14_candidate"
    )


def test_audit_failure_after_commit_requires_recovery(
    tmp_path,
    monkeypatch,
):
    champion_path = (
        tmp_path
        / "champion_config.json"
    )

    audit_path = (
        tmp_path
        / "promotion_audit_history.json"
    )

    initialize_champion_config(
        "strategy_14",
        CHAMPION_PARAMETERS,
        path=champion_path,
    )

    def failing_audit(
        **kwargs,
    ):
        raise PromotionAuditError(
            "simulated audit failure"
        )

    monkeypatch.setattr(
        promotion_transaction,
        "append_promotion_audit_record",
        failing_audit,
    )

    with pytest.raises(
        PromotionTransactionError
    ) as exc_info:
        execute_atomic_champion_promotion(
            experiment_result=(
                _experiment()
            ),
            proposal=_proposal(),
            promotion_request=_request(),
            champion_path=(
                champion_path
            ),
            audit_path=(
                audit_path
            ),
        )

    assert (
        exc_info.value.status
        == PROMOTION_TX_RECOVERY_REQUIRED
    )

    assert (
        load_champion_config(
            champion_path
        )[
            "champion_version"
        ]
        == "strategy_14_candidate"
    )


def test_rejected_transaction_writes_no_audit(
    tmp_path,
):
    champion_path = (
        tmp_path
        / "champion_config.json"
    )

    audit_path = (
        tmp_path
        / "promotion_audit_history.json"
    )

    initialize_champion_config(
        "strategy_14",
        CHAMPION_PARAMETERS,
        path=champion_path,
    )

    request = _request()

    request[
        "manual_approval_received"
    ] = False

    with pytest.raises(
        PromotionTransactionError
    ):
        execute_atomic_champion_promotion(
            experiment_result=(
                _experiment()
            ),
            proposal=_proposal(),
            promotion_request=request,
            champion_path=(
                champion_path
            ),
            audit_path=(
                audit_path
            ),
        )

    assert not audit_path.exists()

    assert (
        load_champion_config(
            champion_path
        )[
            "champion_version"
        ]
        == "strategy_14"
    )


def test_audit_inputs_are_not_mutated(
    tmp_path,
):
    path = (
        tmp_path
        / "promotion_audit_history.json"
    )

    old = _champion()

    new = _champion(
        "strategy_14_candidate",
        CANDIDATE_PARAMETERS,
    )

    request = _request()

    old_before = deepcopy(
        old
    )

    new_before = deepcopy(
        new
    )

    request_before = deepcopy(
        request
    )

    append_promotion_audit_record(
        previous_champion=old,
        new_champion=new,
        promotion_request=request,
        path=path,
        recorded_at=(
            "2026-09-29T12:00:00+00:00"
        ),
    )

    assert old == old_before
    assert new == new_before
    assert request == request_before


def test_audit_records_locked_safety_boundaries(
    tmp_path,
):
    path = (
        tmp_path
        / "promotion_audit_history.json"
    )

    record = _append(
        path
    )

    assert (
        record[
            "manual_approval_received"
        ]
        is True
    )

    assert (
        record[
            "requires_manual_execution"
        ]
        is True
    )

    assert (
        record[
            "automatic_execution"
        ]
        is False
    )

    assert (
        record[
            "automatic_champion_promotion_allowed"
        ]
        is False
    )

    assert (
        record[
            "unattended_promotion_allowed"
        ]
        is False
    )

    assert (
        record[
            "real_money_execution_allowed"
        ]
        is False
    )

    assert (
        record[
            "automatic_rollback_allowed"
        ]
        is False
    )
