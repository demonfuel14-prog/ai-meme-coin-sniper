from dataclasses import replace

import pytest

from python.production_paper_epoch_contract import (
    PRODUCTION_PAPER_ACTIVE_FILENAME,
    PRODUCTION_PAPER_ARCHIVE_DIRECTORY,
    PRODUCTION_PAPER_EPOCH_CONTRACT_VERSION,
    PRODUCTION_PAPER_EPOCH_ID,
    PRODUCTION_PAPER_STARTING_BALANCE_USD,
    ProductionPaperArchiveEvidence,
    new_production_paper_epoch_definition,
    production_paper_safety_boundary,
    rollover_preconditions_satisfied,
    validate_archive_evidence,
    validate_new_production_paper_epoch,
    validate_production_paper_safety_boundary,
)


def _valid_archive_evidence():
    digest = "a" * 64

    return ProductionPaperArchiveEvidence(
        source_filename=PRODUCTION_PAPER_ACTIVE_FILENAME,
        archive_relative_path=(
            PRODUCTION_PAPER_ARCHIVE_DIRECTORY
            + "/production_paper_pre_v1.json"
        ),
        source_sha256=digest,
        archive_sha256=digest,
        source_size_bytes=1_900_000,
        archive_size_bytes=1_900_000,
    )


def test_contract_version_is_frozen():
    assert (
        PRODUCTION_PAPER_EPOCH_CONTRACT_VERSION
        == "production_paper_epoch_contract_v1"
    )


def test_fresh_epoch_is_exactly_1000_simulated_usd():
    epoch = new_production_paper_epoch_definition()

    assert epoch.epoch_id == PRODUCTION_PAPER_EPOCH_ID
    assert epoch.starting_balance_usd == 1000.0
    assert epoch.virtual_balance_usd == 1000.0
    assert epoch.open_position_count == 0
    assert epoch.closed_trade_count == 0
    assert epoch.realized_pnl_usd == 0.0
    assert epoch.unrealized_pnl_usd == 0.0

    assert PRODUCTION_PAPER_STARTING_BALANCE_USD == 1000.0

    validate_new_production_paper_epoch(epoch)


def test_safety_boundary_is_simulation_only():
    boundary = production_paper_safety_boundary()

    validate_production_paper_safety_boundary(boundary)

    assert boundary.simulation_only is True
    assert boundary.railway_is_production_paper_target is True

    assert (
        boundary.local_development_account_is_reset_target
        is False
    )

    assert boundary.writer_must_be_stopped_before_rollover is True
    assert boundary.archive_required_before_initialization is True
    assert boundary.archive_hash_verification_required is True
    assert boundary.destructive_directory_reset_allowed is False

    assert boundary.wallet_authority is False
    assert boundary.private_key_handling is False
    assert boundary.seed_phrase_handling is False
    assert boundary.real_money_execution is False
    assert boundary.live_order_authority is False
    assert boundary.leverage_allowed is False
    assert boundary.borrowing_allowed is False
    assert boundary.short_selling_allowed is False


def test_safety_boundary_rejects_live_authority():
    boundary = production_paper_safety_boundary()

    unsafe = replace(
        boundary,
        live_order_authority=True,
    )

    with pytest.raises(ValueError):
        validate_production_paper_safety_boundary(unsafe)


def test_safety_boundary_rejects_local_reset_target():
    boundary = production_paper_safety_boundary()

    unsafe = replace(
        boundary,
        local_development_account_is_reset_target=True,
    )

    with pytest.raises(ValueError):
        validate_production_paper_safety_boundary(unsafe)


def test_fresh_epoch_rejects_nonzero_positions():
    epoch = new_production_paper_epoch_definition()

    invalid = replace(
        epoch,
        open_position_count=1,
    )

    with pytest.raises(ValueError):
        validate_new_production_paper_epoch(invalid)


def test_fresh_epoch_rejects_old_account_balance():
    epoch = new_production_paper_epoch_definition()

    invalid = replace(
        epoch,
        virtual_balance_usd=74.68,
    )

    with pytest.raises(ValueError):
        validate_new_production_paper_epoch(invalid)


def test_archive_evidence_accepts_matching_integrity():
    evidence = _valid_archive_evidence()

    validate_archive_evidence(evidence)


def test_archive_evidence_rejects_hash_mismatch():
    evidence = _valid_archive_evidence()

    invalid = replace(
        evidence,
        archive_sha256="b" * 64,
    )

    with pytest.raises(ValueError):
        validate_archive_evidence(invalid)


def test_archive_evidence_rejects_size_mismatch():
    evidence = _valid_archive_evidence()

    invalid = replace(
        evidence,
        archive_size_bytes=evidence.source_size_bytes + 1,
    )

    with pytest.raises(ValueError):
        validate_archive_evidence(invalid)


def test_archive_must_use_production_epoch_archive_directory():
    evidence = _valid_archive_evidence()

    invalid = replace(
        evidence,
        archive_relative_path="somewhere_else/archive.json",
    )

    with pytest.raises(ValueError):
        validate_archive_evidence(invalid)


def test_rollover_requires_writer_to_be_stopped():
    evidence = _valid_archive_evidence()

    assert (
        rollover_preconditions_satisfied(
            writer_stopped=False,
            archive_evidence=evidence,
        )
        is False
    )

    assert (
        rollover_preconditions_satisfied(
            writer_stopped=True,
            archive_evidence=evidence,
        )
        is True
    )


def test_rollover_rejects_invalid_archive():
    evidence = _valid_archive_evidence()

    invalid = replace(
        evidence,
        archive_sha256="b" * 64,
    )

    assert (
        rollover_preconditions_satisfied(
            writer_stopped=True,
            archive_evidence=invalid,
        )
        is False
    )
