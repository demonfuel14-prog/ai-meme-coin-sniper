from copy import deepcopy
from datetime import datetime, timezone
import json

import pytest

from python.production_paper_epoch_lineage import (
    AUTOMATIC_CHAMPION_PROMOTION_ALLOWED,
    EPOCH_LINEAGE_FILENAME,
    EPOCH_LINEAGE_SCHEMA_VERSION,
    HISTORICAL_EVIDENCE_POLICY,
    PRODUCTION_PAPER_ENVIRONMENT,
    PRODUCTION_PAPER_MODE,
    PRODUCTION_PAPER_STARTING_BALANCE_USD,
    ProductionPaperEpochLineageError,
    build_epoch_lineage,
    default_validation_run_id,
    epoch_lineage_sha256,
    generate_epoch_id,
    load_epoch_lineage,
    save_epoch_lineage,
    serialize_epoch_lineage,
    validate_epoch_id,
    validate_epoch_lineage,
)


CREATED_AT = "2026-09-30T04:00:00+00:00"
REVISION = "89d22e6"

PREDECESSOR_ID = "legacy_pre_phase15"

PREDECESSOR_ARCHIVE = (
    "backups/production_paper_epochs/"
    "legacy_pre_phase15"
)

PREDECESSOR_HASH = "a" * 64


def _metadata():
    return build_epoch_lineage(
        epoch_id=(
            "production_paper_20260930T040000Z"
        ),
        created_at=CREATED_AT,
        code_revision=REVISION,
        predecessor_epoch_id=PREDECESSOR_ID,
        predecessor_archive_relative_path=(
            PREDECESSOR_ARCHIVE
        ),
        predecessor_manifest_sha256=(
            PREDECESSOR_HASH
        ),
    )


def test_contract_constants_are_frozen():
    assert EPOCH_LINEAGE_SCHEMA_VERSION == (
        "production_paper_epoch_lineage_v1"
    )

    assert EPOCH_LINEAGE_FILENAME == (
        "production_paper_epoch.json"
    )

    assert PRODUCTION_PAPER_ENVIRONMENT == (
        "railway_production_paper"
    )

    assert PRODUCTION_PAPER_MODE == (
        "simulation_only"
    )

    assert (
        PRODUCTION_PAPER_STARTING_BALANCE_USD
        == 1_000.0
    )

    assert HISTORICAL_EVIDENCE_POLICY == (
        "archive_preserve"
    )

    assert (
        AUTOMATIC_CHAMPION_PROMOTION_ALLOWED
        is False
    )


def test_epoch_id_generation_is_deterministic():
    timestamp = datetime(
        2026,
        9,
        30,
        4,
        5,
        6,
        tzinfo=timezone.utc,
    )

    assert generate_epoch_id(timestamp) == (
        "production_paper_20260930T040506Z"
    )


def test_epoch_id_converts_to_utc():
    timestamp = datetime.fromisoformat(
        "2026-09-30T00:05:06-04:00"
    )

    assert generate_epoch_id(timestamp) == (
        "production_paper_20260930T040506Z"
    )


def test_naive_epoch_timestamp_is_rejected():
    timestamp = datetime(
        2026,
        9,
        30,
        4,
        5,
        6,
    )

    with pytest.raises(
        ProductionPaperEpochLineageError
    ):
        generate_epoch_id(timestamp)


@pytest.mark.parametrize(
    "epoch_id",
    [
        "",
        "../escape",
        "epoch/id",
        "epoch\\id",
        ".hidden",
        "epoch id",
    ],
)
def test_unsafe_epoch_ids_are_rejected(
    epoch_id,
):
    with pytest.raises(
        ProductionPaperEpochLineageError
    ):
        validate_epoch_id(epoch_id)


def test_validation_namespace_is_epoch_owned():
    epoch_id = (
        "production_paper_20260930T040000Z"
    )

    assert default_validation_run_id(
        epoch_id
    ) == (
        "production_paper_20260930T040000Z"
        "_validation_1"
    )


def test_build_lineage_with_predecessor():
    metadata = _metadata()

    assert metadata["predecessor"] == {
        "epoch_id": PREDECESSOR_ID,
        "archive_relative_path": (
            PREDECESSOR_ARCHIVE
        ),
        "manifest_sha256": PREDECESSOR_HASH,
    }


def test_build_lineage_without_predecessor():
    metadata = build_epoch_lineage(
        epoch_id=(
            "production_paper_20260930T040000Z"
        ),
        created_at=CREATED_AT,
        code_revision=REVISION,
    )

    assert metadata["predecessor"] is None


def test_partial_predecessor_is_rejected():
    with pytest.raises(
        ProductionPaperEpochLineageError,
        match="provide",
    ):
        build_epoch_lineage(
            epoch_id=(
                "production_paper_20260930T040000Z"
            ),
            created_at=CREATED_AT,
            code_revision=REVISION,
            predecessor_epoch_id=(
                PREDECESSOR_ID
            ),
        )


def test_self_predecessor_is_rejected():
    epoch_id = (
        "production_paper_20260930T040000Z"
    )

    with pytest.raises(
        ProductionPaperEpochLineageError
    ):
        build_epoch_lineage(
            epoch_id=epoch_id,
            created_at=CREATED_AT,
            code_revision=REVISION,
            predecessor_epoch_id=epoch_id,
            predecessor_archive_relative_path=(
                PREDECESSOR_ARCHIVE
            ),
            predecessor_manifest_sha256=(
                PREDECESSOR_HASH
            ),
        )


def test_bad_predecessor_hash_is_rejected():
    with pytest.raises(
        ProductionPaperEpochLineageError
    ):
        build_epoch_lineage(
            epoch_id=(
                "production_paper_20260930T040000Z"
            ),
            created_at=CREATED_AT,
            code_revision=REVISION,
            predecessor_epoch_id=(
                PREDECESSOR_ID
            ),
            predecessor_archive_relative_path=(
                PREDECESSOR_ARCHIVE
            ),
            predecessor_manifest_sha256="bad",
        )


def test_bad_archive_path_is_rejected():
    with pytest.raises(
        ProductionPaperEpochLineageError
    ):
        build_epoch_lineage(
            epoch_id=(
                "production_paper_20260930T040000Z"
            ),
            created_at=CREATED_AT,
            code_revision=REVISION,
            predecessor_epoch_id=(
                PREDECESSOR_ID
            ),
            predecessor_archive_relative_path=(
                "../escape"
            ),
            predecessor_manifest_sha256=(
                PREDECESSOR_HASH
            ),
        )


def test_bad_git_revision_is_rejected():
    with pytest.raises(
        ProductionPaperEpochLineageError
    ):
        build_epoch_lineage(
            epoch_id=(
                "production_paper_20260930T040000Z"
            ),
            created_at=CREATED_AT,
            code_revision="not-a-revision",
        )


def test_fresh_balance_cannot_be_changed():
    metadata = _metadata()
    metadata["starting_balance_usd"] = 500.0

    with pytest.raises(
        ProductionPaperEpochLineageError,
        match="1,000",
    ):
        validate_epoch_lineage(metadata)


def test_simulation_mode_cannot_be_changed():
    metadata = _metadata()
    metadata["mode"] = "live"

    with pytest.raises(
        ProductionPaperEpochLineageError
    ):
        validate_epoch_lineage(metadata)


def test_environment_cannot_be_changed():
    metadata = _metadata()
    metadata["environment"] = "local"

    with pytest.raises(
        ProductionPaperEpochLineageError
    ):
        validate_epoch_lineage(metadata)


def test_automatic_promotion_cannot_be_enabled():
    metadata = _metadata()

    metadata[
        "automatic_champion_promotion_allowed"
    ] = True

    with pytest.raises(
        ProductionPaperEpochLineageError,
        match="promotion",
    ):
        validate_epoch_lineage(metadata)


def test_historical_evidence_policy_cannot_change():
    metadata = _metadata()

    metadata[
        "historical_evidence_policy"
    ] = "delete"

    with pytest.raises(
        ProductionPaperEpochLineageError
    ):
        validate_epoch_lineage(metadata)


def test_evidence_scope_is_bound_to_epoch():
    metadata = _metadata()

    assert metadata["evidence_scope"] == {
        "paper_account_epoch_id": (
            metadata["epoch_id"]
        ),
        "daily_limits_epoch_id": (
            metadata["epoch_id"]
        ),
        "execution_quality_epoch_id": (
            metadata["epoch_id"]
        ),
        "champion_challenger_epoch_id": (
            metadata["epoch_id"]
        ),
        "held_out_validation_run_id": (
            metadata["validation_run_id"]
        ),
    }


def test_mismatched_evidence_scope_is_rejected():
    metadata = _metadata()

    metadata["evidence_scope"][
        "execution_quality_epoch_id"
    ] = "wrong_epoch"

    with pytest.raises(
        ProductionPaperEpochLineageError,
        match="Evidence scope",
    ):
        validate_epoch_lineage(metadata)


def test_unexpected_field_is_rejected():
    metadata = _metadata()
    metadata["unexpected"] = True

    with pytest.raises(
        ProductionPaperEpochLineageError
    ):
        validate_epoch_lineage(metadata)


def test_serialization_is_deterministic():
    metadata = _metadata()

    first = serialize_epoch_lineage(
        metadata
    )

    second = serialize_epoch_lineage(
        deepcopy(metadata)
    )

    assert first == second


def test_fingerprint_is_deterministic():
    metadata = _metadata()

    assert epoch_lineage_sha256(
        metadata
    ) == epoch_lineage_sha256(
        deepcopy(metadata)
    )

    assert len(
        epoch_lineage_sha256(metadata)
    ) == 64


def test_save_and_load_round_trip(tmp_path):
    path = (
        tmp_path
        / EPOCH_LINEAGE_FILENAME
    )

    metadata = _metadata()

    save_epoch_lineage(
        path,
        metadata,
    )

    loaded = load_epoch_lineage(path)

    assert loaded == metadata


def test_save_refuses_overwrite_by_default(
    tmp_path,
):
    path = (
        tmp_path
        / EPOCH_LINEAGE_FILENAME
    )

    metadata = _metadata()

    save_epoch_lineage(
        path,
        metadata,
    )

    with pytest.raises(
        FileExistsError
    ):
        save_epoch_lineage(
            path,
            metadata,
        )


def test_explicit_overwrite_is_supported(
    tmp_path,
):
    path = (
        tmp_path
        / EPOCH_LINEAGE_FILENAME
    )

    first = _metadata()

    second = build_epoch_lineage(
        epoch_id=(
            "production_paper_20261001T040000Z"
        ),
        created_at=(
            "2026-10-01T04:00:00+00:00"
        ),
        code_revision=REVISION,
    )

    save_epoch_lineage(
        path,
        first,
    )

    save_epoch_lineage(
        path,
        second,
        overwrite=True,
    )

    assert load_epoch_lineage(
        path
    ) == second


def test_invalid_persisted_json_is_rejected(
    tmp_path,
):
    path = (
        tmp_path
        / EPOCH_LINEAGE_FILENAME
    )

    path.write_text(
        "{not-json",
        encoding="utf-8",
    )

    with pytest.raises(
        ProductionPaperEpochLineageError
    ):
        load_epoch_lineage(path)


def test_missing_lineage_is_rejected(
    tmp_path,
):
    with pytest.raises(
        FileNotFoundError
    ):
        load_epoch_lineage(
            tmp_path
            / EPOCH_LINEAGE_FILENAME
        )


def test_custom_validation_namespace_is_allowed():
    metadata = build_epoch_lineage(
        epoch_id=(
            "production_paper_20260930T040000Z"
        ),
        created_at=CREATED_AT,
        code_revision=REVISION,
        validation_run_id=(
            "phase15_forward_validation_1"
        ),
    )

    assert metadata["validation_run_id"] == (
        "phase15_forward_validation_1"
    )


def test_created_at_must_be_timezone_aware():
    with pytest.raises(
        ProductionPaperEpochLineageError
    ):
        build_epoch_lineage(
            epoch_id=(
                "production_paper_20260930T040000Z"
            ),
            created_at=(
                "2026-09-30T04:00:00"
            ),
            code_revision=REVISION,
        )


def test_metadata_is_json_serializable():
    metadata = _metadata()

    encoded = json.dumps(metadata)

    assert isinstance(encoded, str)
