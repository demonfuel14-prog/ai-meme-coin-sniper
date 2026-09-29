from __future__ import annotations

from copy import deepcopy
import json

import pytest

from python.champion_config_store import (
    build_champion_config,
    initialize_champion_config,
    load_champion_config,
)
from python.rollback_audit import (
    RollbackAuditError,
    load_rollback_audit_history,
)
import python.manual_rollback as manual_rollback
from python.manual_rollback import (
    ManualRollbackError,
    ROLLBACK_RECOVERY_COMPLETED,
    create_manual_rollback_request,
    evaluate_manual_rollback_gate,
    execute_manual_rollback,
)


SOURCE_PARAMETERS = {
    "score_threshold": 65,
    "stop_loss_pct": 7.5,
    "take_profit_pct": 20.0,
}

TARGET_PARAMETERS = {
    "score_threshold": 70,
    "stop_loss_pct": 7.5,
    "take_profit_pct": 20.0,
}


def _source():
    return build_champion_config(
        "strategy_14",
        SOURCE_PARAMETERS,
    )


def _target():
    return build_champion_config(
        "strategy_15",
        TARGET_PARAMETERS,
    )


def _snapshot():
    return {
        "request_id": "promotion_request_test_001",
        "record_hash": "a" * 64,
        "source_champion": _source(),
        "target_champion": _target(),
        "automatic_rollback_allowed": False,
        "rollback_executed": False,
    }


def _install_snapshot(monkeypatch):
    snapshot = _snapshot()

    def fake_load(_path):
        return [deepcopy(snapshot)]

    monkeypatch.setattr(
        manual_rollback,
        "load_rollback_snapshot_history",
        fake_load,
    )
    return snapshot


def _initialize_target(path):
    initialize_champion_config(
        "strategy_15",
        TARGET_PARAMETERS,
        path=path,
    )


def _request(monkeypatch, champion_path):
    snapshot = _install_snapshot(monkeypatch)
    return create_manual_rollback_request(
        promotion_request_id=snapshot["request_id"],
        snapshot_record_hash=snapshot["record_hash"],
        manual_approval=True,
        champion_path=champion_path,
        snapshot_path=champion_path.with_name(
            "rollback_snapshot_history.json"
        ),
    )


def test_manual_approval_is_required(
    tmp_path,
    monkeypatch,
):
    champion_path = tmp_path / "champion_config.json"
    _initialize_target(champion_path)
    snapshot = _install_snapshot(monkeypatch)

    with pytest.raises(
        ManualRollbackError,
        match="manual rollback approval",
    ):
        create_manual_rollback_request(
            promotion_request_id=snapshot["request_id"],
            snapshot_record_hash=snapshot["record_hash"],
            manual_approval=False,
            champion_path=champion_path,
            snapshot_path=tmp_path / "snapshots.json",
        )


def test_gate_denies_without_literal_manual_approval(
    tmp_path,
    monkeypatch,
):
    champion_path = tmp_path / "champion_config.json"
    _initialize_target(champion_path)
    snapshot = _install_snapshot(monkeypatch)

    result = evaluate_manual_rollback_gate(
        promotion_request_id=snapshot["request_id"],
        snapshot_record_hash=snapshot["record_hash"],
        manual_approval=False,
        champion_path=champion_path,
        snapshot_path=tmp_path / "snapshots.json",
    )

    assert result["authorized_for_manual_rollback"] is False
    assert result["rollback_request"] is None
    assert result["champion_mutation_performed"] is False
    assert result["rollback_executed"] is False
    assert load_champion_config(champion_path) == _target()


def test_request_is_snapshot_bound_and_non_mutating(
    tmp_path,
    monkeypatch,
):
    champion_path = tmp_path / "champion_config.json"
    _initialize_target(champion_path)

    before = load_champion_config(champion_path)
    request = _request(monkeypatch, champion_path)
    after = load_champion_config(champion_path)

    assert before == after == _target()
    assert request["manual_approval_received"] is True
    assert request["requires_manual_execution"] is True
    assert request["automatic_execution"] is False
    assert request["rollback_executed"] is False
    assert request["champion_mutation_performed"] is False
    assert request["automatic_rollback_allowed"] is False
    assert request["real_money_execution_allowed"] is False
    assert request["from_champion_version"] == "strategy_15"
    assert request["to_champion_version"] == "strategy_14"


def test_request_fails_if_current_champion_is_stale(
    tmp_path,
    monkeypatch,
):
    champion_path = tmp_path / "champion_config.json"
    initialize_champion_config(
        "strategy_16",
        TARGET_PARAMETERS,
        path=champion_path,
    )
    snapshot = _install_snapshot(monkeypatch)

    with pytest.raises(
        ManualRollbackError,
        match="no longer matches",
    ):
        create_manual_rollback_request(
            promotion_request_id=snapshot["request_id"],
            snapshot_record_hash=snapshot["record_hash"],
            manual_approval=True,
            champion_path=champion_path,
            snapshot_path=tmp_path / "snapshots.json",
        )


def test_manual_rollback_restores_snapshot_source(
    tmp_path,
    monkeypatch,
):
    champion_path = tmp_path / "champion_config.json"
    audit_path = tmp_path / "rollback_audit_history.json"
    recovery_path = tmp_path / "rollback_recovery_state.json"
    _initialize_target(champion_path)
    request = _request(monkeypatch, champion_path)

    result = execute_manual_rollback(
        rollback_request=request,
        champion_path=champion_path,
        snapshot_path=tmp_path / "snapshots.json",
        audit_path=audit_path,
        recovery_path=recovery_path,
    )

    assert load_champion_config(champion_path) == _source()
    assert result["rollback_executed"] is True
    assert result["champion_mutation_performed"] is True
    assert result["idempotent_replay"] is False
    assert result["automatic_rollback_allowed"] is False
    assert result["real_money_execution_allowed"] is False

    history = load_rollback_audit_history(audit_path)
    assert len(history) == 1
    assert history[0]["from_champion_version"] == "strategy_15"
    assert history[0]["to_champion_version"] == "strategy_14"
    assert history[0]["manual_approval_received"] is True
    assert history[0]["automatic_execution"] is False

    recovery = json.loads(
        recovery_path.read_text(encoding="utf-8")
    )
    assert recovery["status"] == ROLLBACK_RECOVERY_COMPLETED


def test_same_request_is_idempotent_after_completion(
    tmp_path,
    monkeypatch,
):
    champion_path = tmp_path / "champion_config.json"
    audit_path = tmp_path / "rollback_audit_history.json"
    recovery_path = tmp_path / "rollback_recovery_state.json"
    _initialize_target(champion_path)
    request = _request(monkeypatch, champion_path)

    first = execute_manual_rollback(
        rollback_request=request,
        champion_path=champion_path,
        snapshot_path=tmp_path / "snapshots.json",
        audit_path=audit_path,
        recovery_path=recovery_path,
    )
    second = execute_manual_rollback(
        rollback_request=request,
        champion_path=champion_path,
        snapshot_path=tmp_path / "snapshots.json",
        audit_path=audit_path,
        recovery_path=recovery_path,
    )

    assert first["champion_mutation_performed"] is True
    assert second["champion_mutation_performed"] is False
    assert second["idempotent_replay"] is True
    assert second["recovery_performed"] is False
    assert load_champion_config(champion_path) == _source()
    assert len(load_rollback_audit_history(audit_path)) == 1


def test_restart_recovers_after_commit_before_audit(
    tmp_path,
    monkeypatch,
):
    champion_path = tmp_path / "champion_config.json"
    audit_path = tmp_path / "rollback_audit_history.json"
    recovery_path = tmp_path / "rollback_recovery_state.json"
    _initialize_target(champion_path)
    request = _request(monkeypatch, champion_path)

    real_append = manual_rollback.append_rollback_audit_record

    def fail_audit(**_kwargs):
        raise RollbackAuditError("simulated audit failure")

    monkeypatch.setattr(
        manual_rollback,
        "append_rollback_audit_record",
        fail_audit,
    )

    with pytest.raises(
        ManualRollbackError,
        match="restart recovery is required",
    ):
        execute_manual_rollback(
            rollback_request=request,
            champion_path=champion_path,
            snapshot_path=tmp_path / "snapshots.json",
            audit_path=audit_path,
            recovery_path=recovery_path,
        )

    assert load_champion_config(champion_path) == _source()
    assert not audit_path.exists()

    monkeypatch.setattr(
        manual_rollback,
        "append_rollback_audit_record",
        real_append,
    )

    recovered = execute_manual_rollback(
        rollback_request=request,
        champion_path=champion_path,
        snapshot_path=tmp_path / "snapshots.json",
        audit_path=audit_path,
        recovery_path=recovery_path,
    )

    assert recovered["champion_mutation_performed"] is False
    assert recovered["idempotent_replay"] is True
    assert recovered["recovery_performed"] is True
    assert len(load_rollback_audit_history(audit_path)) == 1


def test_tampered_request_fails_before_mutation(
    tmp_path,
    monkeypatch,
):
    champion_path = tmp_path / "champion_config.json"
    _initialize_target(champion_path)
    request = _request(monkeypatch, champion_path)
    request["to_champion_version"] = "strategy_13"

    with pytest.raises(
        ManualRollbackError,
        match="does not match snapshot",
    ):
        execute_manual_rollback(
            rollback_request=request,
            champion_path=champion_path,
            snapshot_path=tmp_path / "snapshots.json",
            audit_path=tmp_path / "audit.json",
            recovery_path=tmp_path / "recovery.json",
        )

    assert load_champion_config(champion_path) == _target()


def test_already_restored_without_recovery_fails_closed(
    tmp_path,
    monkeypatch,
):
    champion_path = tmp_path / "champion_config.json"
    _initialize_target(champion_path)
    request = _request(monkeypatch, champion_path)

    from python.champion_config_store import (
        replace_champion_config_atomically,
    )

    target = _target()
    source = _source()
    replace_champion_config_atomically(
        expected_champion_version=target["champion_version"],
        expected_parameters_fingerprint=target["parameters_fingerprint"],
        champion_version=source["champion_version"],
        parameters=source["parameters"],
        path=champion_path,
    )

    with pytest.raises(
        ManualRollbackError,
        match="without a recoverable COMMITTING journal",
    ):
        execute_manual_rollback(
            rollback_request=request,
            champion_path=champion_path,
            snapshot_path=tmp_path / "snapshots.json",
            audit_path=tmp_path / "audit.json",
            recovery_path=tmp_path / "recovery.json",
        )


def test_rollback_audit_tampering_is_detected(
    tmp_path,
    monkeypatch,
):
    champion_path = tmp_path / "champion_config.json"
    audit_path = tmp_path / "rollback_audit_history.json"
    _initialize_target(champion_path)
    request = _request(monkeypatch, champion_path)

    execute_manual_rollback(
        rollback_request=request,
        champion_path=champion_path,
        snapshot_path=tmp_path / "snapshots.json",
        audit_path=audit_path,
        recovery_path=tmp_path / "recovery.json",
    )

    history = json.loads(
        audit_path.read_text(encoding="utf-8")
    )
    history[0]["to_champion_version"] = "strategy_999"
    audit_path.write_text(
        json.dumps(history),
        encoding="utf-8",
    )

    with pytest.raises(
        RollbackAuditError,
        match="integrity",
    ):
        load_rollback_audit_history(audit_path)
