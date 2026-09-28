"""Minimum-evidence gate for Phase 3 strategy proposals.

This module determines whether the protected Learning Engine
development data contains enough current-Champion evidence to
permit candidate proposal generation.

It does not generate candidates, modify strategies, persist data,
evaluate holdout data, promote Challengers, or place trades.
"""

from __future__ import annotations

import hashlib
import json
import math
from typing import Any

from python.learning_safeguards import (
    LEARNING_SELECTION_FEATURES,
    LearningDataSafeguardError,
    assert_dataset_selection_eligible,
    fingerprint_learning_dataset,
)


PROPOSAL_EVIDENCE_VERSION = "proposal_evidence_v1"

MIN_CHAMPION_DEVELOPMENT_ROWS = 25
MIN_USABLE_OUTCOME_ROWS = 25
MIN_WIN_ROWS = 5
MIN_LOSS_ROWS = 5

_VALID_OUTCOMES = frozenset(
    {
        "win",
        "loss",
        "breakeven",
    }
)

_ALLOWED_SELECTION_ROW_FIELDS = frozenset(
    {
        "schema_version",
        "trade_id",
        "strategy_version",
        "opened_at",
        "features",
        "labels",
        "feature_availability",
    }
)

_ALLOWED_SELECTION_FEATURES = frozenset(
    LEARNING_SELECTION_FEATURES
)


def _validate_selection_view_integrity(
    dataset: dict[str, Any],
) -> None:
    """Validate the structural integrity of a selection view."""

    metadata = dataset.get("metadata")

    if not isinstance(metadata, dict):
        raise LearningDataSafeguardError(
            "Learning dataset metadata is required."
        )

    rows = dataset.get("rows")

    if not isinstance(rows, list):
        raise LearningDataSafeguardError(
            "Learning dataset rows must be a list."
        )

    metadata_rows = metadata.get("rows")

    if (
        isinstance(metadata_rows, bool)
        or not isinstance(metadata_rows, int)
        or metadata_rows != len(rows)
    ):
        raise LearningDataSafeguardError(
            "Selection-view metadata row count "
            "does not match dataset rows."
        )

    source_rows = metadata.get(
        "source_rows"
    )

    if (
        isinstance(source_rows, bool)
        or not isinstance(source_rows, int)
        or source_rows != len(rows)
    ):
        raise LearningDataSafeguardError(
            "Selection-view source row count "
            "does not match dataset rows."
        )

    seen_trade_ids: set[str] = set()

    for row in rows:
        if not isinstance(row, dict):
            raise LearningDataSafeguardError(
                "Selection-view rows must be dictionaries."
            )

        unexpected_fields = (
            set(row)
            - _ALLOWED_SELECTION_ROW_FIELDS
        )

        if unexpected_fields:
            names = ", ".join(
                sorted(unexpected_fields)
            )

            raise LearningDataSafeguardError(
                "Selection view contains "
                "disallowed row fields: "
                f"{names}."
            )

        trade_id = row.get("trade_id")

        if (
            not isinstance(trade_id, str)
            or not trade_id.strip()
        ):
            raise LearningDataSafeguardError(
                "Selection-view trade_id must "
                "be a non-empty string."
            )

        if trade_id in seen_trade_ids:
            raise LearningDataSafeguardError(
                "Selection view contains duplicate "
                f"trade_id: {trade_id}."
            )

        seen_trade_ids.add(trade_id)

        features = row.get("features")

        if not isinstance(features, dict):
            raise LearningDataSafeguardError(
                "Selection-view features must "
                "be a dictionary."
            )

        disallowed_features = (
            set(features)
            - _ALLOWED_SELECTION_FEATURES
        )

        if disallowed_features:
            names = ", ".join(
                sorted(disallowed_features)
            )

            raise LearningDataSafeguardError(
                "Selection view contains "
                "disallowed features: "
                f"{names}."
            )

        availability = row.get(
            "feature_availability"
        )

        if not isinstance(
            availability,
            dict,
        ):
            raise LearningDataSafeguardError(
                "Selection-view feature_availability "
                "must be a dictionary."
            )

        disallowed_availability = (
            set(availability)
            - _ALLOWED_SELECTION_FEATURES
        )

        if disallowed_availability:
            names = ", ".join(
                sorted(
                    disallowed_availability
                )
            )

            raise LearningDataSafeguardError(
                "Selection view contains "
                "disallowed feature-availability "
                f"fields: {names}."
            )

        if any(
            not isinstance(value, bool)
            for value in availability.values()
        ):
            raise LearningDataSafeguardError(
                "Selection-view feature availability "
                "values must be booleans."
            )


def _usable_outcome(
    labels: Any,
) -> str | None:
    """Return a validated outcome or None."""

    if not isinstance(labels, dict):
        return None

    outcome = labels.get("outcome")

    if outcome not in _VALID_OUTCOMES:
        return None

    pnl_value = labels.get(
        "realized_pnl_usd"
    )

    if isinstance(pnl_value, bool):
        return None

    try:
        pnl = float(pnl_value)
    except (TypeError, ValueError):
        return None

    if not math.isfinite(pnl):
        return None

    if outcome == "win" and pnl > 0:
        return outcome

    if outcome == "loss" and pnl < 0:
        return outcome

    if (
        outcome == "breakeven"
        and pnl == 0
    ):
        return outcome

    return None


def _selection_dataset_fingerprint(
    dataset: dict[str, Any],
) -> str | None:
    """Fingerprint valid evidence data without trusting bad values."""

    try:
        return fingerprint_learning_dataset(
            dataset
        )
    except (
        LearningDataSafeguardError,
        TypeError,
        ValueError,
    ):
        return None


def assess_proposal_evidence(
    selection_dataset: dict[str, Any],
    champion_version: str,
) -> dict[str, Any]:
    """Assess current-Champion development evidence.

    Only a sanitized Step 12 development selection view is accepted.
    Holdout data and raw unsanitized development data are rejected.
    """

    assert_dataset_selection_eligible(
        selection_dataset
    )

    metadata = selection_dataset.get(
        "metadata"
    )

    if not isinstance(metadata, dict):
        raise LearningDataSafeguardError(
            "Learning dataset metadata is required."
        )

    if metadata.get("selection_view") is not True:
        raise LearningDataSafeguardError(
            "Proposal evidence requires a sanitized "
            "development selection view."
        )

    _validate_selection_view_integrity(
        selection_dataset
    )

    if (
        not isinstance(
            champion_version,
            str,
        )
        or not champion_version.strip()
    ):
        raise LearningDataSafeguardError(
            "Champion version must be a "
            "non-empty string."
        )

    rows = selection_dataset.get("rows")

    if not isinstance(rows, list):
        raise LearningDataSafeguardError(
            "Learning dataset rows must be a list."
        )

    champion_rows = [
        row
        for row in rows
        if (
            isinstance(row, dict)
            and row.get("strategy_version")
            == champion_version
        )
    ]

    wins = 0
    losses = 0
    breakevens = 0
    invalid_outcome_rows = 0

    for row in champion_rows:
        outcome = _usable_outcome(
            row.get("labels")
        )

        if outcome == "win":
            wins += 1
        elif outcome == "loss":
            losses += 1
        elif outcome == "breakeven":
            breakevens += 1
        else:
            invalid_outcome_rows += 1

    usable_outcome_rows = (
        wins
        + losses
        + breakevens
    )

    fingerprint = (
        _selection_dataset_fingerprint(
            selection_dataset
        )
    )

    blocking_reasons: list[str] = []

    if (
        len(champion_rows)
        < MIN_CHAMPION_DEVELOPMENT_ROWS
    ):
        blocking_reasons.append(
            "minimum_champion_development_rows"
        )

    if (
        usable_outcome_rows
        < MIN_USABLE_OUTCOME_ROWS
    ):
        blocking_reasons.append(
            "minimum_usable_outcome_rows"
        )

    if wins < MIN_WIN_ROWS:
        blocking_reasons.append(
            "minimum_win_rows"
        )

    if losses < MIN_LOSS_ROWS:
        blocking_reasons.append(
            "minimum_loss_rows"
        )

    if fingerprint is None:
        blocking_reasons.append(
            "selection_dataset_fingerprint_unavailable"
        )

    return {
        "version": PROPOSAL_EVIDENCE_VERSION,
        "ready": not blocking_reasons,
        "champion_version": champion_version,
        "development_rows": len(rows),
        "champion_rows": len(
            champion_rows
        ),
        "usable_outcome_rows": (
            usable_outcome_rows
        ),
        "wins": wins,
        "losses": losses,
        "breakevens": breakevens,
        "invalid_outcome_rows": (
            invalid_outcome_rows
        ),
        "minimum_champion_development_rows": (
            MIN_CHAMPION_DEVELOPMENT_ROWS
        ),
        "minimum_usable_outcome_rows": (
            MIN_USABLE_OUTCOME_ROWS
        ),
        "minimum_win_rows": MIN_WIN_ROWS,
        "minimum_loss_rows": MIN_LOSS_ROWS,
        "selection_dataset_fingerprint": (
            fingerprint
        ),
        "blocking_reasons": (
            blocking_reasons
        ),
    }

# Imports used by the protected proposal-data pipeline.
# These names intentionally remain module-level so the pipeline
# boundary can be isolated in tests.
from copy import deepcopy

from python.learning_dataset import (
    build_learning_dataset,
)
from python.learning_safeguards import (
    assert_split_integrity,
    build_purged_chronological_split,
    build_selection_dataset,
)


_PROPOSAL_SELECTION_PROVENANCE = object()


def _fingerprint_proposal_selection_payload(
    dataset: dict[str, Any],
) -> str:
    """Fingerprint the exact protected proposal-selection payload."""

    if not isinstance(dataset, dict):
        raise LearningDataSafeguardError(
            "Proposal selection dataset must be a dict."
        )

    try:
        payload = json.dumps(
            dataset,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")

    except (TypeError, ValueError) as error:
        raise LearningDataSafeguardError(
            "Proposal selection dataset cannot "
            "be fingerprinted."
        ) from error

    return hashlib.sha256(
        payload
    ).hexdigest()


class ProposalSelectionDataset(dict):
    """Selection data created by the protected proposal pipeline."""

    def __init__(
        self,
        dataset: dict[str, Any],
        *,
        _provenance: object,
    ) -> None:
        if (
            _provenance
            is not _PROPOSAL_SELECTION_PROVENANCE
        ):
            raise TypeError(
                "ProposalSelectionDataset must be "
                "created by the protected builder."
            )

        super().__init__(
            deepcopy(dataset)
        )

        self._proposal_selection_provenance = (
            _provenance
        )

        self._proposal_selection_fingerprint = (
            _fingerprint_proposal_selection_payload(
                self
            )
        )


def proposal_selection_provenance_is_valid(
    selection_dataset: Any,
) -> bool:
    """Verify protected origin and reject post-build mutation."""

    if not isinstance(
        selection_dataset,
        ProposalSelectionDataset,
    ):
        return False

    if (
        getattr(
            selection_dataset,
            "_proposal_selection_provenance",
            None,
        )
        is not _PROPOSAL_SELECTION_PROVENANCE
    ):
        return False

    expected_fingerprint = getattr(
        selection_dataset,
        "_proposal_selection_fingerprint",
        None,
    )

    if not isinstance(
        expected_fingerprint,
        str,
    ):
        return False

    try:
        actual_fingerprint = (
            _fingerprint_proposal_selection_payload(
                selection_dataset
            )
        )

    except LearningDataSafeguardError:
        return False

    return (
        expected_fingerprint
        == actual_fingerprint
    )


def build_proposal_selection_dataset(
    closed_trades: list[dict[str, Any]],
) -> ProposalSelectionDataset:
    """Build the protected development view used for proposals.

    The proposal path receives only the sanitized development
    selection view. Holdout rows remain outside strategy selection.

    Split integrity is verified before any development data is
    projected into the proposal-selection view.
    """

    if not isinstance(
        closed_trades,
        list,
    ):
        raise LearningDataSafeguardError(
            "Proposal evidence closed_trades "
            "must be a list."
        )

    for index, trade in enumerate(
        closed_trades
    ):
        if not isinstance(
            trade,
            dict,
        ):
            raise LearningDataSafeguardError(
                "Proposal evidence trade at "
                f"index {index} must be a "
                "dictionary."
            )

    source_trades = deepcopy(
        closed_trades
    )

    learning_dataset = (
        build_learning_dataset(
            source_trades
        )
    )

    learning_split = (
        build_purged_chronological_split(
            learning_dataset
        )
    )

    assert_split_integrity(
        learning_split
    )

    development_dataset = (
        learning_split["development"]
    )

    selection_dataset = (
        build_selection_dataset(
            development_dataset
        )
    )

    return ProposalSelectionDataset(
        selection_dataset,
        _provenance=(
            _PROPOSAL_SELECTION_PROVENANCE
        ),
    )
