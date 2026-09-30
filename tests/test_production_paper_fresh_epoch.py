import json
from pathlib import Path

import pytest

from python.production_paper_archive import (
    COORDINATED_EPOCH_FILES,
    archive_production_epoch,
)
from python.production_paper_epoch_lineage import (
    EPOCH_LINEAGE_FILENAME,
)
from python.production_paper_fresh_epoch import (
    BUNDLE_MANIFEST_FILENAME,
    BUNDLE_MANIFEST_HASH_FILENAME,
    COMPARISON_HISTORY_FILENAME,
    CONTROLLED_TRANSITION_FILES,
    DAILY_LIMIT_STATE_FILENAME,
    EXECUTION_HISTORY_FILENAME,
    FRESH_EPOCH_BUNDLE_VERSION,
    PAPER_HISTORY_FILENAME,
    PRESERVE_IN_PLACE_FILES,
    ROLLOVER_PLAN_FILENAME,
    SHADOW_HISTORY_FILENAME,
    STAGED_REPLACEMENT_FILES,
    FreshEpochBuilderError,
    build_fresh_epoch_bundle,
    build_fresh_paper_state,
    build_rollover_plan,
    validate_fresh_paper_state,
    validate_rollover_plan,
    verify_fresh_epoch_bundle,
)


OLD_EPOCH = "legacy_pre_phase15"

NEW_EPOCH = (
    "production_paper_20260930T050000Z"
)

CREATED_AT = "2026-09-30T05:00:00+00:00"

REVISION = "5fddfac"


def _make_data_dir(
    tmp_path: Path,
) -> Path:
    data_dir = tmp_path / "data"
    data_dir.mkdir()

    for index, filename in enumerate(
        COORDINATED_EPOCH_FILES
    ):
        path = data_dir / filename

        if filename == PAPER_HISTORY_FILENAME:
            path.write_text(
                json.dumps({
                    "starting_balance": 1000.0,
                    "virtual_balance": 74.68,
                    "open_positions": [],
                    "closed_trades": [
                        {
                            "realized_pnl_usd": -10.0
                        }
                    ],
                    "created_at": (
                        "2026-09-01T00:00:00+00:00"
                    ),
                    "updated_at": (
                        "2026-09-30T04:00:00+00:00"
                    ),
                }),
                encoding="utf-8",
            )

        elif filename.endswith(".jsonl"):
            path.write_text(
                '{"execution_id":"old-1"}\n',
                encoding="utf-8",
            )

        elif filename in {
            COMPARISON_HISTORY_FILENAME,
            SHADOW_HISTORY_FILENAME,
            "strategy_proposal_history.json",
            "experiment_history.json",
        }:
            path.write_text(
                json.dumps([
                    {
                        "old_record": index
                    }
                ]),
                encoding="utf-8",
            )

        else:
            path.write_text(
                json.dumps({
                    "old_state": index
                }),
                encoding="utf-8",
            )

    return data_dir


def _make_archive(
    data_dir: Path,
) -> Path:
    return archive_production_epoch(
        data_dir=data_dir,
        epoch_id=OLD_EPOCH,
        writer_stopped=True,
        code_revision=REVISION,
        archived_at=(
            "2026-09-30T04:59:00+00:00"
        ),
    )


def _build(
    tmp_path: Path,
):
    data_dir = _make_data_dir(
        tmp_path
    )

    archive_dir = _make_archive(
        data_dir
    )

    staging_root = (
        data_dir
        / "backups"
        / "production_paper_staging"
    )

    bundle_dir = build_fresh_epoch_bundle(
        data_dir=data_dir,
        predecessor_archive_dir=archive_dir,
        staging_root=staging_root,
        epoch_id=NEW_EPOCH,
        created_at=CREATED_AT,
        code_revision=REVISION,
    )

    return (
        data_dir,
        archive_dir,
        bundle_dir,
    )


def test_bundle_version_is_frozen():
    assert FRESH_EPOCH_BUNDLE_VERSION == (
        "production_paper_fresh_epoch_bundle_v1"
    )


def test_fresh_paper_state_is_exactly_1000():
    state = build_fresh_paper_state(
        epoch_id=NEW_EPOCH,
        created_at=CREATED_AT,
    )

    assert state["starting_balance"] == 1000.0
    assert state["virtual_balance"] == 1000.0


def test_fresh_paper_state_has_zero_positions():
    state = build_fresh_paper_state(
        epoch_id=NEW_EPOCH,
        created_at=CREATED_AT,
    )

    assert state["open_positions"] == []


def test_fresh_paper_state_has_zero_trades():
    state = build_fresh_paper_state(
        epoch_id=NEW_EPOCH,
        created_at=CREATED_AT,
    )

    assert state["closed_trades"] == []


def test_fresh_paper_state_is_epoch_bound():
    state = build_fresh_paper_state(
        epoch_id=NEW_EPOCH,
        created_at=CREATED_AT,
    )

    assert state["epoch_id"] == NEW_EPOCH


def test_non_1000_start_is_rejected():
    state = build_fresh_paper_state(
        epoch_id=NEW_EPOCH,
        created_at=CREATED_AT,
    )

    state["starting_balance"] = 500.0

    with pytest.raises(
        FreshEpochBuilderError,
        match="1,000",
    ):
        validate_fresh_paper_state(
            state,
            expected_epoch_id=NEW_EPOCH,
        )


def test_non_1000_virtual_balance_is_rejected():
    state = build_fresh_paper_state(
        epoch_id=NEW_EPOCH,
        created_at=CREATED_AT,
    )

    state["virtual_balance"] = 999.0

    with pytest.raises(
        FreshEpochBuilderError,
        match="1,000",
    ):
        validate_fresh_paper_state(
            state,
            expected_epoch_id=NEW_EPOCH,
        )


def test_open_position_is_rejected():
    state = build_fresh_paper_state(
        epoch_id=NEW_EPOCH,
        created_at=CREATED_AT,
    )

    state["open_positions"].append({
        "symbol": "TEST"
    })

    with pytest.raises(
        FreshEpochBuilderError
    ):
        validate_fresh_paper_state(
            state,
            expected_epoch_id=NEW_EPOCH,
        )


def test_closed_trade_is_rejected():
    state = build_fresh_paper_state(
        epoch_id=NEW_EPOCH,
        created_at=CREATED_AT,
    )

    state["closed_trades"].append({
        "symbol": "TEST"
    })

    with pytest.raises(
        FreshEpochBuilderError
    ):
        validate_fresh_paper_state(
            state,
            expected_epoch_id=NEW_EPOCH,
        )


def test_rollover_plan_preserves_champion():
    plan = build_rollover_plan(
        epoch_id=NEW_EPOCH,
        validation_run_id=(
            f"{NEW_EPOCH}_validation_1"
        ),
    )

    assert plan["champion_policy"] == (
        "preserve_current_champion"
    )

    assert (
        plan[
            "automatic_champion_promotion_allowed"
        ]
        is False
    )


def test_rollover_plan_preserves_history():
    plan = build_rollover_plan(
        epoch_id=NEW_EPOCH,
        validation_run_id=(
            f"{NEW_EPOCH}_validation_1"
        ),
    )

    assert plan[
        "historical_evidence_policy"
    ] == "archive_preserve"


def test_rollover_plan_protects_local_account():
    plan = build_rollover_plan(
        epoch_id=NEW_EPOCH,
        validation_run_id=(
            f"{NEW_EPOCH}_validation_1"
        ),
    )

    assert plan[
        "local_development_policy"
    ] == "never_modify"


def test_rollover_plan_requires_stopped_writer():
    plan = build_rollover_plan(
        epoch_id=NEW_EPOCH,
        validation_run_id=(
            f"{NEW_EPOCH}_validation_1"
        ),
    )

    assert plan["writer_policy"] == (
        "must_be_stopped_before_apply"
    )


def test_held_out_dataset_is_preserved():
    plan = build_rollover_plan(
        epoch_id=NEW_EPOCH,
        validation_run_id=(
            f"{NEW_EPOCH}_validation_1"
        ),
    )

    assert plan["held_out_basis_policy"] == (
        "preserve_dataset_start_new_validation_run"
    )


def test_expected_files_are_reset():
    assert STAGED_REPLACEMENT_FILES == (
        "paper_trade_history.json",
        "simulated_execution_history.jsonl",
        "champion_challenger_history.json",
        "champion_challenger_shadow_history.json",
        "daily_limit_state.json",
        EPOCH_LINEAGE_FILENAME,
    )


def test_learning_and_experiment_history_preserved():
    assert "strategy_proposal_history.json" in (
        PRESERVE_IN_PLACE_FILES
    )

    assert "experiment_history.json" in (
        PRESERVE_IN_PLACE_FILES
    )


def test_runtime_and_scanner_state_preserved():
    assert "runtime_state.json" in (
        PRESERVE_IN_PLACE_FILES
    )

    assert "scanner_state.json" in (
        PRESERVE_IN_PLACE_FILES
    )


def test_active_challenger_requires_transition():
    assert CONTROLLED_TRANSITION_FILES == (
        "challenger_test_state.json",
    )


def test_bundle_builds_from_verified_archive(
    tmp_path,
):
    _, _, bundle_dir = _build(
        tmp_path
    )

    assert bundle_dir.is_dir()

    assert (
        bundle_dir
        / PAPER_HISTORY_FILENAME
    ).is_file()

    assert (
        bundle_dir
        / EPOCH_LINEAGE_FILENAME
    ).is_file()

    assert (
        bundle_dir
        / ROLLOVER_PLAN_FILENAME
    ).is_file()


def test_bundle_verifies_cleanly(tmp_path):
    _, _, bundle_dir = _build(
        tmp_path
    )

    report = verify_fresh_epoch_bundle(
        bundle_dir
    )

    assert report["epoch_id"] == NEW_EPOCH
    assert report["starting_balance_usd"] == 1000.0
    assert report["virtual_balance_usd"] == 1000.0
    assert report["open_positions"] == 0
    assert report["closed_trades"] == 0
    assert report["realized_pnl_usd"] == 0.0
    assert report["unrealized_pnl_usd"] == 0.0


def test_execution_history_starts_empty(
    tmp_path,
):
    _, _, bundle_dir = _build(
        tmp_path
    )

    assert (
        bundle_dir
        / EXECUTION_HISTORY_FILENAME
    ).read_bytes() == b""


def test_comparison_history_starts_empty(
    tmp_path,
):
    _, _, bundle_dir = _build(
        tmp_path
    )

    assert json.loads(
        (
            bundle_dir
            / COMPARISON_HISTORY_FILENAME
        ).read_text(
            encoding="utf-8"
        )
    ) == []


def test_shadow_history_starts_empty(
    tmp_path,
):
    _, _, bundle_dir = _build(
        tmp_path
    )

    assert json.loads(
        (
            bundle_dir
            / SHADOW_HISTORY_FILENAME
        ).read_text(
            encoding="utf-8"
        )
    ) == []


def test_daily_notification_state_starts_empty(
    tmp_path,
):
    _, _, bundle_dir = _build(
        tmp_path
    )

    assert json.loads(
        (
            bundle_dir
            / DAILY_LIMIT_STATE_FILENAME
        ).read_text(
            encoding="utf-8"
        )
    ) == {}


def test_validation_namespace_is_fresh(
    tmp_path,
):
    _, _, bundle_dir = _build(
        tmp_path
    )

    lineage = json.loads(
        (
            bundle_dir
            / EPOCH_LINEAGE_FILENAME
        ).read_text(
            encoding="utf-8"
        )
    )

    assert lineage["validation_run_id"] == (
        f"{NEW_EPOCH}_validation_1"
    )


def test_predecessor_archive_is_linked(
    tmp_path,
):
    _, archive_dir, bundle_dir = _build(
        tmp_path
    )

    lineage = json.loads(
        (
            bundle_dir
            / EPOCH_LINEAGE_FILENAME
        ).read_text(
            encoding="utf-8"
        )
    )

    assert lineage["predecessor"]["epoch_id"] == (
        OLD_EPOCH
    )

    assert lineage["predecessor"][
        "archive_relative_path"
    ].endswith(
        f"production_paper_epochs/{OLD_EPOCH}"
    )

    assert len(
        lineage["predecessor"][
            "manifest_sha256"
        ]
    ) == 64

    assert archive_dir.is_dir()


def test_active_source_files_are_not_modified(
    tmp_path,
):
    data_dir = _make_data_dir(
        tmp_path
    )

    before = {
        filename: (
            data_dir / filename
        ).read_bytes()
        for filename in COORDINATED_EPOCH_FILES
    }

    archive_dir = _make_archive(
        data_dir
    )

    build_fresh_epoch_bundle(
        data_dir=data_dir,
        predecessor_archive_dir=archive_dir,
        staging_root=(
            data_dir
            / "backups"
            / "production_paper_staging"
        ),
        epoch_id=NEW_EPOCH,
        created_at=CREATED_AT,
        code_revision=REVISION,
    )

    after = {
        filename: (
            data_dir / filename
        ).read_bytes()
        for filename in COORDINATED_EPOCH_FILES
    }

    assert after == before


def test_bundle_refuses_overwrite(tmp_path):
    data_dir = _make_data_dir(
        tmp_path
    )

    archive_dir = _make_archive(
        data_dir
    )

    staging_root = (
        data_dir
        / "backups"
        / "production_paper_staging"
    )

    build_fresh_epoch_bundle(
        data_dir=data_dir,
        predecessor_archive_dir=archive_dir,
        staging_root=staging_root,
        epoch_id=NEW_EPOCH,
        created_at=CREATED_AT,
        code_revision=REVISION,
    )

    with pytest.raises(
        FileExistsError
    ):
        build_fresh_epoch_bundle(
            data_dir=data_dir,
            predecessor_archive_dir=archive_dir,
            staging_root=staging_root,
            epoch_id=NEW_EPOCH,
            created_at=CREATED_AT,
            code_revision=REVISION,
        )


def test_tampered_paper_state_is_detected(
    tmp_path,
):
    _, _, bundle_dir = _build(
        tmp_path
    )

    path = (
        bundle_dir
        / PAPER_HISTORY_FILENAME
    )

    path.write_text(
        "{}\n",
        encoding="utf-8",
    )

    with pytest.raises(
        FreshEpochBuilderError
    ):
        verify_fresh_epoch_bundle(
            bundle_dir
        )


def test_tampered_manifest_is_detected(
    tmp_path,
):
    _, _, bundle_dir = _build(
        tmp_path
    )

    path = (
        bundle_dir
        / BUNDLE_MANIFEST_FILENAME
    )

    path.write_text(
        "{}\n",
        encoding="utf-8",
    )

    with pytest.raises(
        FreshEpochBuilderError
    ):
        verify_fresh_epoch_bundle(
            bundle_dir
        )


def test_manifest_hash_sidecar_exists(
    tmp_path,
):
    _, _, bundle_dir = _build(
        tmp_path
    )

    value = (
        bundle_dir
        / BUNDLE_MANIFEST_HASH_FILENAME
    ).read_text(
        encoding="utf-8"
    ).strip()

    assert len(value) == 64


def test_unverified_archive_is_rejected(
    tmp_path,
):
    data_dir = _make_data_dir(
        tmp_path
    )

    archive_dir = _make_archive(
        data_dir
    )

    (
        archive_dir
        / PAPER_HISTORY_FILENAME
    ).write_text(
        "tampered",
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError
    ):
        build_fresh_epoch_bundle(
            data_dir=data_dir,
            predecessor_archive_dir=archive_dir,
            staging_root=(
                data_dir
                / "backups"
                / "production_paper_staging"
            ),
            epoch_id=NEW_EPOCH,
            created_at=CREATED_AT,
            code_revision=REVISION,
        )


def test_archive_outside_data_dir_is_rejected(
    tmp_path,
):
    data_dir = _make_data_dir(
        tmp_path
    )

    outside = (
        tmp_path
        / "outside"
    )

    outside.mkdir()

    with pytest.raises(
        FreshEpochBuilderError,
        match="inside",
    ):
        build_fresh_epoch_bundle(
            data_dir=data_dir,
            predecessor_archive_dir=outside,
            staging_root=(
                data_dir
                / "backups"
                / "production_paper_staging"
            ),
            epoch_id=NEW_EPOCH,
            created_at=CREATED_AT,
            code_revision=REVISION,
        )


def test_rollover_plan_rejects_auto_promotion():
    plan = build_rollover_plan(
        epoch_id=NEW_EPOCH,
        validation_run_id=(
            f"{NEW_EPOCH}_validation_1"
        ),
    )

    plan[
        "automatic_champion_promotion_allowed"
    ] = True

    with pytest.raises(
        FreshEpochBuilderError,
        match="promotion",
    ):
        validate_rollover_plan(plan)


def test_rollover_plan_rejects_local_modification():
    plan = build_rollover_plan(
        epoch_id=NEW_EPOCH,
        validation_run_id=(
            f"{NEW_EPOCH}_validation_1"
        ),
    )

    plan["local_development_policy"] = (
        "modify"
    )

    with pytest.raises(
        FreshEpochBuilderError,
        match="Local",
    ):
        validate_rollover_plan(plan)
