from __future__ import annotations

from pathlib import Path

import pytest

import python.champion_dashboard_status as status_module
from python.champion_config_store import (
    ChampionConfigStoreError,
)
from python.champion_dashboard_status import (
    build_champion_dashboard_status,
    get_dashboard_safety_status,
)


def _paths(tmp_path: Path) -> dict[str, Path]:
    return {
        "champion_config_path": (
            tmp_path / "champion.json"
        ),
        "promotion_audit_path": (
            tmp_path / "promotion_audit.json"
        ),
        "promotion_recovery_path": (
            tmp_path / "promotion_recovery.json"
        ),
        "rollback_snapshot_path": (
            tmp_path / "rollback_snapshots.json"
        ),
        "rollback_audit_path": (
            tmp_path / "rollback_audit.json"
        ),
    }


def test_empty_state_is_safe_and_read_only(
    tmp_path: Path,
) -> None:
    paths = _paths(tmp_path)

    before = sorted(
        path.relative_to(tmp_path)
        for path in tmp_path.rglob("*")
    )

    result = build_champion_dashboard_status(
        **paths
    )

    after = sorted(
        path.relative_to(tmp_path)
        for path in tmp_path.rglob("*")
    )

    assert before == after

    assert result["available"] is True
    assert result["read_only"] is True

    assert result["champion"] == {
        "configured": False,
        "champion_version": None,
        "parameters": None,
        "parameters_fingerprint": None,
    }

    assert (
        result["promotion"]["history_count"]
        == 0
    )
    assert result["promotion"]["latest"] is None
    assert (
        result["promotion"]["recovery"]
        is None
    )

    assert (
        result["rollback"]["snapshot_available"]
        is False
    )
    assert (
        result["rollback"]["snapshot_count"]
        == 0
    )
    assert (
        result["rollback"]["latest_snapshot"]
        is None
    )
    assert (
        result["rollback"]["history_count"]
        == 0
    )
    assert result["rollback"]["latest"] is None


def test_corrupt_champion_fails_closed(
    tmp_path: Path,
) -> None:
    paths = _paths(tmp_path)

    paths["champion_config_path"].write_text(
        "{}",
        encoding="utf-8",
    )

    with pytest.raises(
        ChampionConfigStoreError
    ):
        build_champion_dashboard_status(
            **paths
        )


def test_safety_contract_is_read_only() -> None:
    safety = get_dashboard_safety_status()

    assert (
        safety[
            "automatic_champion_promotion_allowed"
        ]
        is False
    )
    assert (
        safety[
            "unattended_promotion_allowed"
        ]
        is False
    )
    assert (
        safety[
            "real_money_execution_allowed"
        ]
        is False
    )
    assert (
        safety[
            "automatic_rollback_allowed"
        ]
        is False
    )
    assert (
        safety[
            "rollback_requires_manual_approval"
        ]
        is True
    )


def test_valid_records_are_summarized(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    champion = {
        "store_version": "test",
        "champion_version": "strategy_15",
        "parameters": {
            "score_threshold": 75,
            "stop_loss_pct": 0.10,
            "take_profit_pct": 0.20,
        },
        "parameters_fingerprint": "a" * 64,
    }

    promotion = {
        "event_id": "promotion_audit_request_1",
        "recorded_at": "2026-09-29T00:00:00+00:00",
        "request_id": "request_1",
        "test_id": "test_1",
        "proposal_id": "proposal_1",
        "transaction_status": "COMPLETED",
        "from_champion_version": "strategy_14",
        "to_champion_version": "strategy_15",
        "manual_approval_received": True,
        "automatic_execution": False,
    }

    recovery = {
        "status": "COMPLETED",
        "request_id": "request_1",
        "test_id": "test_1",
        "proposal_id": "proposal_1",
        "source_champion": {
            "champion_version": "strategy_14"
        },
        "target_champion": {
            "champion_version": "strategy_15"
        },
    }

    snapshot = {
        "snapshot_id": (
            "rollback_snapshot_request_1"
        ),
        "request_id": "request_1",
        "test_id": "test_1",
        "proposal_id": "proposal_1",
        "created_at": (
            "2026-09-29T00:00:00+00:00"
        ),
        "source_champion": {
            "champion_version": "strategy_14"
        },
        "target_champion": {
            "champion_version": "strategy_15"
        },
        "automatic_rollback_allowed": False,
        "rollback_executed": False,
    }

    rollback = {
        "event_id": "rollback_audit_rollback_1",
        "recorded_at": "2026-09-29T01:00:00+00:00",
        "rollback_request_id": "rollback_1",
        "promotion_request_id": "request_1",
        "from_champion_version": "strategy_15",
        "to_champion_version": "strategy_14",
        "manual_approval_received": True,
        "automatic_execution": False,
        "rollback_executed": True,
    }

    monkeypatch.setattr(
        status_module,
        "load_champion_config",
        lambda path: champion,
    )
    monkeypatch.setattr(
        status_module,
        "load_promotion_audit_history",
        lambda path: [promotion],
    )
    monkeypatch.setattr(
        status_module,
        "load_promotion_recovery_state",
        lambda path: recovery,
    )
    monkeypatch.setattr(
        status_module,
        "load_rollback_snapshot_history",
        lambda path: [snapshot],
    )
    monkeypatch.setattr(
        status_module,
        "load_rollback_audit_history",
        lambda path: [rollback],
    )

    result = build_champion_dashboard_status(
        **_paths(tmp_path)
    )

    assert (
        result["champion"]["configured"]
        is True
    )
    assert (
        result["champion"]["champion_version"]
        == "strategy_15"
    )
    assert (
        result["champion"]["parameters"][
            "score_threshold"
        ]
        == 75
    )

    assert (
        result["promotion"]["history_count"]
        == 1
    )
    assert (
        result["promotion"]["latest"][
            "from_champion_version"
        ]
        == "strategy_14"
    )
    assert (
        result["promotion"]["latest"][
            "to_champion_version"
        ]
        == "strategy_15"
    )
    assert (
        result["promotion"]["recovery"]["status"]
        == "COMPLETED"
    )

    assert (
        result["rollback"]["snapshot_available"]
        is True
    )
    assert (
        result["rollback"]["snapshot_count"]
        == 1
    )
    assert (
        result["rollback"]["history_count"]
        == 1
    )
    assert (
        result["rollback"]["latest"][
            "to_champion_version"
        ]
        == "strategy_14"
    )


def test_status_module_imports_no_mutators() -> None:
    source = Path(
        "python/champion_dashboard_status.py"
    ).read_text(
        encoding="utf-8-sig"
    )

    forbidden = (
        "replace_champion_config_atomically",
        "append_promotion_audit_record",
        "append_pre_promotion_rollback_snapshot",
        "append_rollback_audit_record",
        "execute_manual_rollback",
        "execute_champion_promotion",
    )

    for name in forbidden:
        assert name not in source


def test_dashboard_has_read_only_status_wiring() -> None:
    source = Path("dashboard.py").read_text(
        encoding="utf-8-sig"
    )

    assert (
        '/api/champion-status'
        in source
    )

    assert (
        'id="phase5ChampionVersion"'
        in source
    )
    assert (
        'id="phase5ChampionFingerprint"'
        in source
    )
    assert (
        'id="phase5ChampionParameters"'
        in source
    )
    assert (
        'id="phase5PromotionHistory"'
        in source
    )
    assert (
        'id="phase5PromotionRecovery"'
        in source
    )
    assert (
        'id="phase5RollbackSnapshots"'
        in source
    )
    assert (
        'id="phase5RollbackHistory"'
        in source
    )
    assert (
        'id="phase5PromotionSafety"'
        in source
    )
    assert (
        'id="phase5RollbackSafety"'
        in source
    )
    assert (
        "updatePhase5ChampionStatus"
        in source
    )

    unsafe_route_fragments = (
        '/api/champion-status", methods=["POST"]',
        "/api/champion-status', methods=['POST']",
        '/api/champion-status", methods=["PUT"]',
        '/api/champion-status", methods=["PATCH"]',
        '/api/champion-status", methods=["DELETE"]',
    )

    for fragment in unsafe_route_fragments:
        assert fragment not in source
