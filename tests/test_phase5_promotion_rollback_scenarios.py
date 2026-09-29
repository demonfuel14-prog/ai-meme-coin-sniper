"""Phase 5 deterministic Champion promotion/rollback scenarios.

These tests exercise the existing protected control plane end-to-end.
They add no production behavior and never enable automatic promotion,
automatic rollback, unattended promotion, or real-money execution.
"""

from __future__ import annotations

from copy import deepcopy
import importlib.util
import inspect
import json
from pathlib import Path

import pytest

import python.champion_promotion_transaction as transaction_module
import python.manual_rollback as rollback_module

from python.champion_config_store import (
    initialize_champion_config,
    load_champion_config,
)
from python.champion_promotion_contract import (
    AUTOMATIC_CHAMPION_PROMOTION_ALLOWED,
    AUTOMATIC_ROLLBACK_ALLOWED,
    PROMOTION_TX_COMPLETED,
    PROMOTION_TX_RECOVERY_REQUIRED,
    REAL_MONEY_EXECUTION_ALLOWED,
    ROLLBACK_REQUIRES_MANUAL_APPROVAL,
    UNATTENDED_PROMOTION_ALLOWED,
)
from python.champion_promotion_transaction import (
    PromotionTransactionError,
    execute_atomic_champion_promotion,
)
from python.champion_versioning import (
    generate_next_champion_version,
)
from python.manual_rollback import (
    ManualRollbackError,
    ROLLBACK_RECOVERY_COMPLETED,
    create_manual_rollback_request,
    execute_manual_rollback,
)
from python.promotion_audit import (
    PromotionAuditError,
    load_promotion_audit_history,
)
from python.promotion_recovery import (
    load_promotion_recovery_state,
)
from python.rollback_audit import (
    RollbackAuditError,
    load_rollback_audit_history,
)
from python.rollback_snapshot import (
    RollbackSnapshotError,
    load_rollback_snapshot_history,
)


def _load_promotion_support():
    """Reuse the already-tested canonical Phase 5 fixtures."""

    path = (
        Path(__file__).resolve().parent
        / "test_promotion_recovery.py"
    )

    spec = importlib.util.spec_from_file_location(
        "_phase5_promotion_support",
        path,
    )

    if spec is None or spec.loader is None:
        raise RuntimeError(
            "Could not load promotion test support."
        )

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    return module


PROMOTION_SUPPORT = _load_promotion_support()


def _paths(tmp_path):
    return {
        "champion": (
            tmp_path / "champion_config.json"
        ),
        "promotion_audit": (
            tmp_path / "promotion_audit_history.json"
        ),
        "promotion_recovery": (
            tmp_path / "promotion_recovery_state.json"
        ),
        "proposal_history": (
            tmp_path / "strategy_proposal_history.json"
        ),
        "challenger_state": (
            tmp_path / "challenger_test_state.json"
        ),
        "rollback_snapshot": (
            tmp_path / "rollback_snapshot_history.json"
        ),
        "rollback_audit": (
            tmp_path / "rollback_audit_history.json"
        ),
        "rollback_recovery": (
            tmp_path / "rollback_recovery_state.json"
        ),
    }


def _promotion_inputs():
    experiment = deepcopy(
        PROMOTION_SUPPORT._experiment()
    )
    proposal = deepcopy(
        PROMOTION_SUPPORT._proposal()
    )
    request = deepcopy(
        PROMOTION_SUPPORT._request()
    )

    request["target_champion_version"] = (
        generate_next_champion_version(
            request["from_champion_version"]
        )
    )

    assert (
        request["from_champion_version"]
        == "strategy_14"
    )
    assert (
        request["candidate_version"]
        == "strategy_14_candidate"
    )
    assert (
        request["target_champion_version"]
        == "strategy_15"
    )

    return experiment, proposal, request


def _initialize_source(paths, request):
    return initialize_champion_config(
        request["from_champion_version"],
        request["from_parameters"],
        path=paths["champion"],
    )


def _execute_promotion(
    paths,
    experiment,
    proposal,
    request,
):
    return execute_atomic_champion_promotion(
        experiment_result=experiment,
        proposal=proposal,
        promotion_request=request,
        champion_path=paths["champion"],
        audit_path=paths["promotion_audit"],
        recovery_path=paths["promotion_recovery"],
        proposal_history_path=(
            paths["proposal_history"]
        ),
        challenger_test_state_path=(
            paths["challenger_state"]
        ),
        rollback_snapshot_path=(
            paths["rollback_snapshot"]
        ),
    )


def _promote(paths):
    experiment, proposal, request = (
        _promotion_inputs()
    )

    source = _initialize_source(
        paths,
        request,
    )

    result = _execute_promotion(
        paths,
        experiment,
        proposal,
        request,
    )

    return (
        experiment,
        proposal,
        request,
        source,
        result,
    )


def _create_rollback_request(
    paths,
    snapshot,
    *,
    manual_approval=True,
):
    return create_manual_rollback_request(
        promotion_request_id=(
            snapshot["request_id"]
        ),
        snapshot_record_hash=(
            snapshot["record_hash"]
        ),
        manual_approval=manual_approval,
        champion_path=paths["champion"],
        snapshot_path=paths["rollback_snapshot"],
    )


def _execute_rollback(
    paths,
    rollback_request,
):
    """Invoke the existing executor using its live path signature.

    Step 15 intentionally owns the rollback API. This adapter
    only maps deterministic temporary paths to that API and
    fails if an unknown required parameter ever appears.
    """

    values = {
        "rollback_request": rollback_request,
        "champion_path": paths["champion"],
        "champion_config_path": paths["champion"],
        "snapshot_path": paths["rollback_snapshot"],
        "rollback_snapshot_path": (
            paths["rollback_snapshot"]
        ),
        "audit_path": paths["rollback_audit"],
        "rollback_audit_path": (
            paths["rollback_audit"]
        ),
        "recovery_path": paths["rollback_recovery"],
        "rollback_recovery_path": (
            paths["rollback_recovery"]
        ),
    }

    signature = inspect.signature(
        execute_manual_rollback
    )

    kwargs = {}
    missing = []

    for name, parameter in (
        signature.parameters.items()
    ):
        if parameter.kind in (
            inspect.Parameter.VAR_POSITIONAL,
            inspect.Parameter.VAR_KEYWORD,
        ):
            continue

        if name in values:
            kwargs[name] = values[name]
            continue

        if (
            parameter.default
            is inspect.Parameter.empty
        ):
            missing.append(name)

    if missing:
        raise AssertionError(
            "Step 18 does not know how to supply "
            "required rollback executor parameter(s): "
            + ", ".join(missing)
        )

    return execute_manual_rollback(
        **kwargs
    )


def _assert_global_safety_contract():
    assert (
        AUTOMATIC_CHAMPION_PROMOTION_ALLOWED
        is False
    )
    assert UNATTENDED_PROMOTION_ALLOWED is False
    assert REAL_MONEY_EXECUTION_ALLOWED is False
    assert AUTOMATIC_ROLLBACK_ALLOWED is False
    assert ROLLBACK_REQUIRES_MANUAL_APPROVAL is True


def _assert_promotion_safety(result):
    assert (
        result[
            "automatic_champion_promotion_allowed"
        ]
        is False
    )
    assert (
        result["unattended_promotion_allowed"]
        is False
    )
    assert (
        result["real_money_execution_allowed"]
        is False
    )
    assert (
        result["automatic_rollback_allowed"]
        is False
    )
    assert result["rollback_executed"] is False


def _assert_rollback_audit_safety(record):
    assert (
        record[
            "automatic_champion_promotion_allowed"
        ]
        is False
    )
    assert (
        record["unattended_promotion_allowed"]
        is False
    )
    assert (
        record["real_money_execution_allowed"]
        is False
    )
    assert (
        record["automatic_rollback_allowed"]
        is False
    )
    assert record["rollback_executed"] is True


def test_deterministic_manual_promotion_then_rollback_round_trip(
    tmp_path,
):
    _assert_global_safety_contract()

    paths = _paths(tmp_path)

    (
        _experiment,
        _proposal,
        request,
        source,
        promotion,
    ) = _promote(paths)

    assert (
        promotion["status"]
        == PROMOTION_TX_COMPLETED
    )
    assert (
        promotion["transaction_executed"]
        is True
    )
    assert (
        promotion["champion_mutation_performed"]
        is True
    )

    _assert_promotion_safety(promotion)

    promoted = load_champion_config(
        paths["champion"]
    )

    assert (
        promoted["champion_version"]
        == "strategy_15"
    )
    assert (
        promoted["parameters"]
        == request["candidate_parameters"]
    )

    promotion_history = (
        load_promotion_audit_history(
            paths["promotion_audit"]
        )
    )

    assert len(promotion_history) == 1
    assert (
        promotion_history[0][
            "from_champion_version"
        ]
        == "strategy_14"
    )
    assert (
        promotion_history[0][
            "to_champion_version"
        ]
        == "strategy_15"
    )

    snapshots = (
        load_rollback_snapshot_history(
            paths["rollback_snapshot"]
        )
    )

    assert len(snapshots) == 1

    snapshot = snapshots[0]

    assert snapshot["source_champion"] == source
    assert snapshot["target_champion"] == promoted
    assert (
        snapshot["automatic_rollback_allowed"]
        is False
    )
    assert snapshot["rollback_executed"] is False

    rollback_request = (
        _create_rollback_request(
            paths,
            snapshot,
        )
    )

    rollback = _execute_rollback(
        paths,
        rollback_request,
    )

    assert rollback["rollback_executed"] is True
    assert (
        rollback["automatic_rollback_allowed"]
        is False
    )

    restored = load_champion_config(
        paths["champion"]
    )

    assert restored == source
    assert (
        restored["champion_version"]
        == "strategy_14"
    )

    rollback_history = (
        load_rollback_audit_history(
            paths["rollback_audit"]
        )
    )

    assert len(rollback_history) == 1

    rollback_record = rollback_history[0]

    assert (
        rollback_record[
            "from_champion_version"
        ]
        == "strategy_15"
    )
    assert (
        rollback_record[
            "to_champion_version"
        ]
        == "strategy_14"
    )

    _assert_rollback_audit_safety(
        rollback_record
    )

    # Rollback never rewrites immutable promotion
    # or rollback-snapshot history.
    assert (
        len(
            load_promotion_audit_history(
                paths["promotion_audit"]
            )
        )
        == 1
    )
    assert (
        load_rollback_snapshot_history(
            paths["rollback_snapshot"]
        )
        == snapshots
    )

    recovery = json.loads(
        paths["rollback_recovery"].read_text(
            encoding="utf-8-sig"
        )
    )

    assert (
        recovery["status"]
        == ROLLBACK_RECOVERY_COMPLETED
    )

    _assert_global_safety_contract()


def test_repeated_promotion_is_deterministic_noop(
    tmp_path,
):
    paths = _paths(tmp_path)

    (
        experiment,
        proposal,
        request,
        _source,
        first,
    ) = _promote(paths)

    assert (
        first["status"]
        == PROMOTION_TX_COMPLETED
    )

    champion_before = (
        paths["champion"].read_bytes()
    )
    audit_before = (
        paths["promotion_audit"].read_bytes()
    )
    snapshot_before = (
        paths["rollback_snapshot"].read_bytes()
    )

    second = _execute_promotion(
        paths,
        experiment,
        proposal,
        request,
    )

    assert (
        second["status"]
        == PROMOTION_TX_COMPLETED
    )
    assert second["idempotent_replay"] is True
    assert second["transaction_executed"] is False
    assert (
        second["champion_mutation_performed"]
        is False
    )

    _assert_promotion_safety(second)

    assert (
        paths["champion"].read_bytes()
        == champion_before
    )
    assert (
        paths["promotion_audit"].read_bytes()
        == audit_before
    )
    assert (
        paths["rollback_snapshot"].read_bytes()
        == snapshot_before
    )

    assert (
        len(
            load_promotion_audit_history(
                paths["promotion_audit"]
            )
        )
        == 1
    )
    assert (
        len(
            load_rollback_snapshot_history(
                paths["rollback_snapshot"]
            )
        )
        == 1
    )


def test_stale_champion_rejects_promotion_without_mutation(
    tmp_path,
):
    paths = _paths(tmp_path)

    experiment, proposal, request = (
        _promotion_inputs()
    )

    initialize_champion_config(
        "strategy_15",
        request["from_parameters"],
        path=paths["champion"],
    )

    original = paths["champion"].read_bytes()

    with pytest.raises(
        PromotionTransactionError
    ):
        _execute_promotion(
            paths,
            experiment,
            proposal,
            request,
        )

    assert (
        paths["champion"].read_bytes()
        == original
    )

    assert (
        load_promotion_audit_history(
            paths["promotion_audit"]
        )
        == []
    )

    assert (
        load_rollback_snapshot_history(
            paths["rollback_snapshot"]
        )
        == []
    )

    _assert_global_safety_contract()


def test_post_commit_promotion_crash_recovers_without_second_mutation(
    tmp_path,
    monkeypatch,
):
    paths = _paths(tmp_path)

    experiment, proposal, request = (
        _promotion_inputs()
    )

    _initialize_source(
        paths,
        request,
    )

    real_append = (
        transaction_module
        .append_promotion_audit_record
    )

    def fail_audit(**_kwargs):
        raise PromotionAuditError(
            "deterministic Step 18 crash"
        )

    monkeypatch.setattr(
        transaction_module,
        "append_promotion_audit_record",
        fail_audit,
    )

    with pytest.raises(
        PromotionTransactionError
    ) as exc_info:
        _execute_promotion(
            paths,
            experiment,
            proposal,
            request,
        )

    assert (
        exc_info.value.status
        == PROMOTION_TX_RECOVERY_REQUIRED
    )

    committed = load_champion_config(
        paths["champion"]
    )

    assert (
        committed["champion_version"]
        == "strategy_15"
    )

    assert (
        load_promotion_audit_history(
            paths["promotion_audit"]
        )
        == []
    )

    assert (
        len(
            load_rollback_snapshot_history(
                paths["rollback_snapshot"]
            )
        )
        == 1
    )

    champion_before_retry = (
        paths["champion"].read_bytes()
    )

    monkeypatch.setattr(
        transaction_module,
        "append_promotion_audit_record",
        real_append,
    )

    recovered = _execute_promotion(
        paths,
        experiment,
        proposal,
        request,
    )

    assert (
        recovered["status"]
        == PROMOTION_TX_COMPLETED
    )
    assert (
        recovered["idempotent_replay"]
        is True
    )
    assert (
        recovered["transaction_executed"]
        is False
    )
    assert (
        recovered["champion_mutation_performed"]
        is False
    )

    assert (
        paths["champion"].read_bytes()
        == champion_before_retry
    )

    assert (
        len(
            load_promotion_audit_history(
                paths["promotion_audit"]
            )
        )
        == 1
    )

    assert (
        len(
            load_rollback_snapshot_history(
                paths["rollback_snapshot"]
            )
        )
        == 1
    )

    recovery = load_promotion_recovery_state(
        paths["promotion_recovery"]
    )

    assert (
        recovery["status"]
        == PROMOTION_TX_COMPLETED
    )

    _assert_promotion_safety(recovered)


def test_repeated_manual_rollback_is_idempotent(
    tmp_path,
):
    paths = _paths(tmp_path)

    (
        _experiment,
        _proposal,
        _request,
        source,
        _promotion,
    ) = _promote(paths)

    snapshot = (
        load_rollback_snapshot_history(
            paths["rollback_snapshot"]
        )[0]
    )

    rollback_request = (
        _create_rollback_request(
            paths,
            snapshot,
        )
    )

    first = _execute_rollback(
        paths,
        rollback_request,
    )

    assert first["rollback_executed"] is True
    assert (
        load_champion_config(
            paths["champion"]
        )
        == source
    )

    champion_before = (
        paths["champion"].read_bytes()
    )
    audit_before = (
        paths["rollback_audit"].read_bytes()
    )
    snapshot_before = (
        paths["rollback_snapshot"].read_bytes()
    )

    _execute_rollback(
        paths,
        rollback_request,
    )

    assert (
        paths["champion"].read_bytes()
        == champion_before
    )
    assert (
        paths["rollback_audit"].read_bytes()
        == audit_before
    )
    assert (
        paths["rollback_snapshot"].read_bytes()
        == snapshot_before
    )

    assert (
        len(
            load_rollback_audit_history(
                paths["rollback_audit"]
            )
        )
        == 1
    )

    _assert_global_safety_contract()


def test_post_commit_rollback_crash_recovers_without_second_restore(
    tmp_path,
    monkeypatch,
):
    paths = _paths(tmp_path)

    (
        _experiment,
        _proposal,
        _request,
        source,
        _promotion,
    ) = _promote(paths)

    snapshot = (
        load_rollback_snapshot_history(
            paths["rollback_snapshot"]
        )[0]
    )

    rollback_request = (
        _create_rollback_request(
            paths,
            snapshot,
        )
    )

    real_append = (
        rollback_module
        .append_rollback_audit_record
    )

    def fail_audit(**_kwargs):
        raise RollbackAuditError(
            "deterministic Step 18 rollback crash"
        )

    monkeypatch.setattr(
        rollback_module,
        "append_rollback_audit_record",
        fail_audit,
    )

    with pytest.raises(
        ManualRollbackError
    ):
        _execute_rollback(
            paths,
            rollback_request,
        )

    restored_after_crash = (
        load_champion_config(
            paths["champion"]
        )
    )

    assert restored_after_crash == source

    assert (
        load_rollback_audit_history(
            paths["rollback_audit"]
        )
        == []
    )

    champion_before_retry = (
        paths["champion"].read_bytes()
    )

    monkeypatch.setattr(
        rollback_module,
        "append_rollback_audit_record",
        real_append,
    )

    _execute_rollback(
        paths,
        rollback_request,
    )

    assert (
        paths["champion"].read_bytes()
        == champion_before_retry
    )

    history = load_rollback_audit_history(
        paths["rollback_audit"]
    )

    assert len(history) == 1

    recovery = json.loads(
        paths["rollback_recovery"].read_text(
            encoding="utf-8-sig"
        )
    )

    assert (
        recovery["status"]
        == ROLLBACK_RECOVERY_COMPLETED
    )

    _assert_rollback_audit_safety(
        history[0]
    )
    _assert_global_safety_contract()


def test_tampered_rollback_snapshot_fails_closed(
    tmp_path,
):
    paths = _paths(tmp_path)

    (
        _experiment,
        _proposal,
        _request,
        _source,
        _promotion,
    ) = _promote(paths)

    promoted_before = (
        paths["champion"].read_bytes()
    )

    raw = json.loads(
        paths["rollback_snapshot"].read_text(
            encoding="utf-8-sig"
        )
    )

    raw[0]["source_champion"][
        "champion_version"
    ] = "tampered"

    paths["rollback_snapshot"].write_text(
        json.dumps(
            raw,
            indent=2,
        ),
        encoding="utf-8",
    )

    with pytest.raises(
        RollbackSnapshotError
    ):
        load_rollback_snapshot_history(
            paths["rollback_snapshot"]
        )

    assert (
        paths["champion"].read_bytes()
        == promoted_before
    )

    assert (
        load_rollback_audit_history(
            paths["rollback_audit"]
        )
        == []
    )

    _assert_global_safety_contract()


def test_tampered_rollback_audit_fails_closed(
    tmp_path,
):
    paths = _paths(tmp_path)

    (
        _experiment,
        _proposal,
        _request,
        source,
        _promotion,
    ) = _promote(paths)

    snapshot = (
        load_rollback_snapshot_history(
            paths["rollback_snapshot"]
        )[0]
    )

    rollback_request = (
        _create_rollback_request(
            paths,
            snapshot,
        )
    )

    _execute_rollback(
        paths,
        rollback_request,
    )

    assert (
        load_champion_config(
            paths["champion"]
        )
        == source
    )

    champion_before = (
        paths["champion"].read_bytes()
    )

    raw = json.loads(
        paths["rollback_audit"].read_text(
            encoding="utf-8-sig"
        )
    )

    raw[0]["record_hash"] = "0" * 64

    paths["rollback_audit"].write_text(
        json.dumps(
            raw,
            indent=2,
        ),
        encoding="utf-8",
    )

    with pytest.raises(
        RollbackAuditError
    ):
        load_rollback_audit_history(
            paths["rollback_audit"]
        )

    assert (
        paths["champion"].read_bytes()
        == champion_before
    )

    _assert_global_safety_contract()


def test_manual_rollback_requires_explicit_approval(
    tmp_path,
):
    paths = _paths(tmp_path)

    (
        _experiment,
        _proposal,
        _request,
        _source,
        _promotion,
    ) = _promote(paths)

    snapshot = (
        load_rollback_snapshot_history(
            paths["rollback_snapshot"]
        )[0]
    )

    promoted_before = (
        paths["champion"].read_bytes()
    )

    with pytest.raises(
        ManualRollbackError
    ):
        _create_rollback_request(
            paths,
            snapshot,
            manual_approval=False,
        )

    assert (
        paths["champion"].read_bytes()
        == promoted_before
    )

    assert (
        load_rollback_audit_history(
            paths["rollback_audit"]
        )
        == []
    )

    _assert_global_safety_contract()
