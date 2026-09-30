"""Phase 15 production-paper epoch rollover contract.

This module defines the safety boundary for transitioning the existing
Railway paper account into a new forward-validation paper epoch.

It contains no Railway mutation logic and no live execution authority.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
import re


PRODUCTION_PAPER_EPOCH_CONTRACT_VERSION = (
    "production_paper_epoch_contract_v1"
)

PRODUCTION_PAPER_EPOCH_ID = "production_paper_v1"

PRODUCTION_PAPER_STARTING_BALANCE_USD = 1_000.0

PRODUCTION_PAPER_ACTIVE_FILENAME = (
    "paper_trade_history.json"
)

PRODUCTION_PAPER_ARCHIVE_DIRECTORY = (
    "backups/production_paper_epochs"
)

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


@dataclass(frozen=True)
class ProductionPaperSafetyBoundary:
    """Authority boundary for the production-paper rollover."""

    simulation_only: bool = True
    railway_is_production_paper_target: bool = True
    local_development_account_is_reset_target: bool = False

    writer_must_be_stopped_before_rollover: bool = True
    archive_required_before_initialization: bool = True
    archive_hash_verification_required: bool = True
    destructive_directory_reset_allowed: bool = False

    wallet_authority: bool = False
    private_key_handling: bool = False
    seed_phrase_handling: bool = False
    real_money_execution: bool = False
    live_order_authority: bool = False
    leverage_allowed: bool = False
    borrowing_allowed: bool = False
    short_selling_allowed: bool = False

    automatic_champion_promotion: bool = False
    automatic_champion_rollback: bool = False
    automatic_parameter_selection: bool = False


@dataclass(frozen=True)
class ProductionPaperEpochDefinition:
    """Required initial accounting state for a new paper epoch."""

    epoch_id: str
    starting_balance_usd: float
    virtual_balance_usd: float
    open_position_count: int
    closed_trade_count: int
    realized_pnl_usd: float
    unrealized_pnl_usd: float


@dataclass(frozen=True)
class ProductionPaperArchiveEvidence:
    """Integrity evidence for the account preserved before rollover."""

    source_filename: str
    archive_relative_path: str
    source_sha256: str
    archive_sha256: str
    source_size_bytes: int
    archive_size_bytes: int


def production_paper_safety_boundary() -> ProductionPaperSafetyBoundary:
    """Return the frozen Phase 15 production-paper authority boundary."""

    return ProductionPaperSafetyBoundary()


def new_production_paper_epoch_definition(
    *,
    epoch_id: str = PRODUCTION_PAPER_EPOCH_ID,
) -> ProductionPaperEpochDefinition:
    """Return the required accounting state for a fresh paper epoch."""

    return ProductionPaperEpochDefinition(
        epoch_id=epoch_id,
        starting_balance_usd=PRODUCTION_PAPER_STARTING_BALANCE_USD,
        virtual_balance_usd=PRODUCTION_PAPER_STARTING_BALANCE_USD,
        open_position_count=0,
        closed_trade_count=0,
        realized_pnl_usd=0.0,
        unrealized_pnl_usd=0.0,
    )


def validate_production_paper_safety_boundary(
    boundary: ProductionPaperSafetyBoundary,
) -> None:
    """Fail closed if the production-paper authority boundary changes."""

    required_true = {
        "simulation_only": boundary.simulation_only,
        "railway_is_production_paper_target": (
            boundary.railway_is_production_paper_target
        ),
        "writer_must_be_stopped_before_rollover": (
            boundary.writer_must_be_stopped_before_rollover
        ),
        "archive_required_before_initialization": (
            boundary.archive_required_before_initialization
        ),
        "archive_hash_verification_required": (
            boundary.archive_hash_verification_required
        ),
    }

    required_false = {
        "local_development_account_is_reset_target": (
            boundary.local_development_account_is_reset_target
        ),
        "destructive_directory_reset_allowed": (
            boundary.destructive_directory_reset_allowed
        ),
        "wallet_authority": boundary.wallet_authority,
        "private_key_handling": boundary.private_key_handling,
        "seed_phrase_handling": boundary.seed_phrase_handling,
        "real_money_execution": boundary.real_money_execution,
        "live_order_authority": boundary.live_order_authority,
        "leverage_allowed": boundary.leverage_allowed,
        "borrowing_allowed": boundary.borrowing_allowed,
        "short_selling_allowed": boundary.short_selling_allowed,
        "automatic_champion_promotion": (
            boundary.automatic_champion_promotion
        ),
        "automatic_champion_rollback": (
            boundary.automatic_champion_rollback
        ),
        "automatic_parameter_selection": (
            boundary.automatic_parameter_selection
        ),
    }

    invalid_true = [
        name
        for name, value in required_true.items()
        if value is not True
    ]

    invalid_false = [
        name
        for name, value in required_false.items()
        if value is not False
    ]

    if invalid_true or invalid_false:
        details = sorted(invalid_true + invalid_false)
        raise ValueError(
            "Unsafe production-paper boundary: "
            + ", ".join(details)
        )


def validate_new_production_paper_epoch(
    epoch: ProductionPaperEpochDefinition,
) -> None:
    """Validate the exact accounting state required for a fresh epoch."""

    if not isinstance(epoch.epoch_id, str) or not epoch.epoch_id.strip():
        raise ValueError("epoch_id must be a non-empty string")

    numeric_values = {
        "starting_balance_usd": epoch.starting_balance_usd,
        "virtual_balance_usd": epoch.virtual_balance_usd,
        "realized_pnl_usd": epoch.realized_pnl_usd,
        "unrealized_pnl_usd": epoch.unrealized_pnl_usd,
    }

    for name, value in numeric_values.items():
        if isinstance(value, bool):
            raise ValueError(f"{name} must be numeric")

        try:
            numeric = float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"{name} must be numeric"
            ) from exc

        if not math.isfinite(numeric):
            raise ValueError(f"{name} must be finite")

    if float(epoch.starting_balance_usd) != 1_000.0:
        raise ValueError(
            "fresh production-paper starting balance must be 1000.0"
        )

    if float(epoch.virtual_balance_usd) != 1_000.0:
        raise ValueError(
            "fresh production-paper virtual balance must be 1000.0"
        )

    if epoch.open_position_count != 0:
        raise ValueError(
            "fresh production-paper epoch must have zero open positions"
        )

    if epoch.closed_trade_count != 0:
        raise ValueError(
            "fresh production-paper epoch must have zero closed trades"
        )

    if float(epoch.realized_pnl_usd) != 0.0:
        raise ValueError(
            "fresh production-paper realized P/L must be zero"
        )

    if float(epoch.unrealized_pnl_usd) != 0.0:
        raise ValueError(
            "fresh production-paper unrealized P/L must be zero"
        )


def validate_archive_evidence(
    evidence: ProductionPaperArchiveEvidence,
) -> None:
    """Validate preservation evidence before rollover may proceed."""

    if evidence.source_filename != PRODUCTION_PAPER_ACTIVE_FILENAME:
        raise ValueError(
            "archive source must be the active production paper file"
        )

    if not evidence.archive_relative_path:
        raise ValueError("archive path is required")

    normalized_archive = evidence.archive_relative_path.replace(
        "\\",
        "/",
    )

    required_prefix = PRODUCTION_PAPER_ARCHIVE_DIRECTORY + "/"

    if not normalized_archive.startswith(required_prefix):
        raise ValueError(
            "archive must be inside the production-paper archive directory"
        )

    for name, digest in (
        ("source_sha256", evidence.source_sha256),
        ("archive_sha256", evidence.archive_sha256),
    ):
        if not isinstance(digest, str):
            raise ValueError(f"{name} must be a SHA-256 string")

        if not _SHA256_RE.fullmatch(digest):
            raise ValueError(f"{name} must be a lowercase SHA-256 digest")

    if evidence.source_sha256 != evidence.archive_sha256:
        raise ValueError(
            "archive SHA-256 does not match source SHA-256"
        )

    if (
        not isinstance(evidence.source_size_bytes, int)
        or isinstance(evidence.source_size_bytes, bool)
        or evidence.source_size_bytes <= 0
    ):
        raise ValueError(
            "source_size_bytes must be a positive integer"
        )

    if (
        not isinstance(evidence.archive_size_bytes, int)
        or isinstance(evidence.archive_size_bytes, bool)
        or evidence.archive_size_bytes <= 0
    ):
        raise ValueError(
            "archive_size_bytes must be a positive integer"
        )

    if evidence.source_size_bytes != evidence.archive_size_bytes:
        raise ValueError(
            "archive byte size does not match source byte size"
        )


def rollover_preconditions_satisfied(
    *,
    writer_stopped: bool,
    archive_evidence: ProductionPaperArchiveEvidence,
) -> bool:
    """Return True only when rollover preservation requirements pass."""

    if writer_stopped is not True:
        return False

    try:
        validate_archive_evidence(archive_evidence)
    except ValueError:
        return False

    return True
