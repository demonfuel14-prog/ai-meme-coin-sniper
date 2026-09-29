from copy import deepcopy
import json

import pytest

from python.champion_config_store import (
    build_champion_config,
)
from python.rollback_snapshot import (
    ROLLBACK_SNAPSHOT_GENESIS_HASH,
    ROLLBACK_SNAPSHOT_VERSION,
    RollbackSnapshotError,
    append_pre_promotion_rollback_snapshot,
    build_rollback_snapshot_record,
    load_rollback_snapshot_history,
    validate_rollback_snapshot_history,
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


def _request():
    return {
        "request_id": "request_001",
        "request_version": "promotion_request_v1",
        "test_id": "test_001",
        "proposal_id": "proposal_001",
        "from_champion_version": "strategy_14",
        "candidate_version": "strategy_14_candidate",
        "target_champion_version": "strategy_15",
        "from_parameters": deepcopy(
            SOURCE_PARAMETERS
        ),
        "candidate_parameters": deepcopy(
            TARGET_PARAMETERS
        ),
        "automatic_execution": False,
        "automatic_rollback_allowed": False,
        "rollback_executed": False,
    }


def test_build_snapshot_preserves_exact_source():
    source = _source()
    target = _target()

    record = build_rollback_snapshot_record(
        previous_champion=source,
        new_champion=target,
        promotion_request=_request(),
        previous_record_hash=(
            ROLLBACK_SNAPSHOT_GENESIS_HASH
        ),
        created_at=(
            "2026-09-29T00:00:00+00:00"
        ),
    )

    assert (
        record["snapshot_version"]
        == ROLLBACK_SNAPSHOT_VERSION
    )
    assert record["source_champion"] == source
    assert record["target_champion"] == target
    assert (
        record["source_champion"]
        is not source
    )
    assert (
        record["automatic_rollback_allowed"]
        is False
    )
    assert record["rollback_executed"] is False


def test_append_and_load_snapshot(tmp_path):
    path = tmp_path / "rollback.json"

    record = (
        append_pre_promotion_rollback_snapshot(
            previous_champion=_source(),
            new_champion=_target(),
            promotion_request=_request(),
            path=path,
        )
    )

    history = (
        load_rollback_snapshot_history(
            path
        )
    )

    assert history == [record]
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


def test_exact_retry_is_idempotent(tmp_path):
    path = tmp_path / "rollback.json"

    first = (
        append_pre_promotion_rollback_snapshot(
            previous_champion=_source(),
            new_champion=_target(),
            promotion_request=_request(),
            path=path,
        )
    )

    before = path.read_bytes()

    second = (
        append_pre_promotion_rollback_snapshot(
            previous_champion=_source(),
            new_champion=_target(),
            promotion_request=_request(),
            path=path,
        )
    )

    after = path.read_bytes()

    assert first == second
    assert before == after
    assert len(
        load_rollback_snapshot_history(
            path
        )
    ) == 1


def test_conflicting_request_reuse_fails_closed(
    tmp_path,
):
    path = tmp_path / "rollback.json"

    append_pre_promotion_rollback_snapshot(
        previous_champion=_source(),
        new_champion=_target(),
        promotion_request=_request(),
        path=path,
    )

    changed = _request()
    changed["candidate_parameters"] = {
        **TARGET_PARAMETERS,
        "score_threshold": 71,
    }

    with pytest.raises(
        RollbackSnapshotError
    ):
        append_pre_promotion_rollback_snapshot(
            previous_champion=_source(),
            new_champion=_target(),
            promotion_request=changed,
            path=path,
        )


def test_tampered_record_hash_fails_closed(
    tmp_path,
):
    path = tmp_path / "rollback.json"

    append_pre_promotion_rollback_snapshot(
        previous_champion=_source(),
        new_champion=_target(),
        promotion_request=_request(),
        path=path,
    )

    raw = json.loads(
        path.read_text(
            encoding="utf-8"
        )
    )

    raw[0]["source_champion"][
        "champion_version"
    ] = "strategy_999"

    path.write_text(
        json.dumps(raw),
        encoding="utf-8",
    )

    with pytest.raises(
        RollbackSnapshotError
    ):
        load_rollback_snapshot_history(
            path
        )


def test_broken_hash_chain_fails_closed():
    first = build_rollback_snapshot_record(
        previous_champion=_source(),
        new_champion=_target(),
        promotion_request=_request(),
        previous_record_hash=(
            ROLLBACK_SNAPSHOT_GENESIS_HASH
        ),
        created_at=(
            "2026-09-29T00:00:00+00:00"
        ),
    )

    second_request = _request()
    second_request["request_id"] = (
        "request_002"
    )
    second_request["test_id"] = "test_002"
    second_request["proposal_id"] = (
        "proposal_002"
    )

    second = build_rollback_snapshot_record(
        previous_champion=_source(),
        new_champion=_target(),
        promotion_request=second_request,
        previous_record_hash=(
            ROLLBACK_SNAPSHOT_GENESIS_HASH
        ),
        created_at=(
            "2026-09-29T00:01:00+00:00"
        ),
    )

    with pytest.raises(
        RollbackSnapshotError
    ):
        validate_rollback_snapshot_history(
            [first, second]
        )


def test_corrupt_json_fails_closed(tmp_path):
    path = tmp_path / "rollback.json"

    path.write_text(
        "{not json",
        encoding="utf-8",
    )

    with pytest.raises(
        RollbackSnapshotError
    ):
        load_rollback_snapshot_history(
            path
        )


def test_source_version_mismatch_fails_closed(
    tmp_path,
):
    request = _request()
    request["from_champion_version"] = (
        "strategy_13"
    )

    with pytest.raises(
        RollbackSnapshotError
    ):
        append_pre_promotion_rollback_snapshot(
            previous_champion=_source(),
            new_champion=_target(),
            promotion_request=request,
            path=tmp_path / "rollback.json",
        )


def test_target_version_mismatch_fails_closed(
    tmp_path,
):
    request = _request()
    request["target_champion_version"] = (
        "strategy_99"
    )

    with pytest.raises(
        RollbackSnapshotError
    ):
        append_pre_promotion_rollback_snapshot(
            previous_champion=_source(),
            new_champion=_target(),
            promotion_request=request,
            path=tmp_path / "rollback.json",
        )


def test_snapshot_never_enables_rollback(
    tmp_path,
):
    record = (
        append_pre_promotion_rollback_snapshot(
            previous_champion=_source(),
            new_champion=_target(),
            promotion_request=_request(),
            path=tmp_path / "rollback.json",
        )
    )

    assert (
        record["automatic_rollback_allowed"]
        is False
    )
    assert record["rollback_executed"] is False
