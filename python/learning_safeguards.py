"""Overfitting and data-leakage safeguards for the Phase 3 Learning Engine.

This module protects strategy-selection work from accidentally using
future information or outcome-only fields.

It does not modify strategies, promote Challengers, or place trades.
"""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import math
from typing import Any

from python.learning_dataset import (
    CORE_FEATURES,
    EXECUTION_OUTCOME_FEATURES,
    LABEL_FIELDS,
    OPTIONAL_MARKET_FEATURES,
)


LEARNING_SAFEGUARD_VERSION = "learning_safeguards_v1"

LEARNING_REVIEWED_FEATURES = tuple(
    dict.fromkeys(
        [
            *CORE_FEATURES,
            *OPTIONAL_MARKET_FEATURES,
        ]
    )
)

POST_SIGNAL_ENTRY_EXECUTION_FEATURES = frozenset(
    {
        "entry_price",
        "entry_slippage_pct",
        "entry_latency_ms",
        "entry_fees_usd",
        "entry_partial_fill",
    }
)

LEARNING_SELECTION_FEATURES = tuple(
    field
    for field in LEARNING_REVIEWED_FEATURES
    if field not in POST_SIGNAL_ENTRY_EXECUTION_FEATURES
)

_FORBIDDEN_SELECTION_FEATURES = frozenset(
    [
        *EXECUTION_OUTCOME_FEATURES,
        *LABEL_FIELDS,
        "outcome",
    ]
)


class LearningDataSafeguardError(ValueError):
    """Raised when learning data violates a safety boundary."""


def _parse_timestamp(
    value: Any,
    field_name: str,
) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise LearningDataSafeguardError(
            f"{field_name} must be a non-empty ISO timestamp."
        )

    try:
        parsed = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )
    except ValueError as exc:
        raise LearningDataSafeguardError(
            f"{field_name} is not a valid ISO timestamp: {value!r}"
        ) from exc

    if (
        parsed.tzinfo is None
        or parsed.utcoffset() is None
    ):
        raise LearningDataSafeguardError(
            f"{field_name} must include timezone information."
        )

    return parsed.astimezone(timezone.utc)


def validate_learning_row_for_selection(
    row: dict[str, Any],
) -> None:
    if not isinstance(row, dict):
        raise LearningDataSafeguardError(
            "Learning row must be a dictionary."
        )

    features = row.get("features")

    if not isinstance(features, dict):
        raise LearningDataSafeguardError(
            "Learning row features must be a dictionary."
        )

    feature_names = set(features)

    leaked_fields = (
        feature_names
        & _FORBIDDEN_SELECTION_FEATURES
    )

    if leaked_fields:
        leaked = ", ".join(
            sorted(leaked_fields)
        )

        raise LearningDataSafeguardError(
            "Outcome or exit data cannot be used as "
            f"selection features: {leaked}"
        )

    unknown_features = (
        feature_names
        - set(LEARNING_REVIEWED_FEATURES)
    )

    if unknown_features:
        unknown = ", ".join(
            sorted(unknown_features)
        )

        raise LearningDataSafeguardError(
            "Unreviewed features cannot be used for "
            f"strategy selection: {unknown}"
        )


def selection_features_from_row(
    row: dict[str, Any],
) -> dict[str, Any]:
    """Return only features approved for strategy selection."""

    validate_learning_row_for_selection(row)

    features = row["features"]

    return {
        field: features.get(field)
        for field in LEARNING_SELECTION_FEATURES
    }


def assert_dataset_selection_eligible(
    dataset: dict[str, Any],
) -> None:
    if not isinstance(dataset, dict):
        raise LearningDataSafeguardError(
            "Learning dataset must be a dictionary."
        )

    metadata = dataset.get("metadata")

    if not isinstance(metadata, dict):
        raise LearningDataSafeguardError(
            "Learning dataset metadata is required."
        )

    if metadata.get("split_role") != "development":
        raise LearningDataSafeguardError(
            "Only the development split may be used "
            "for strategy selection."
        )

    if metadata.get("selection_eligible") is not True:
        raise LearningDataSafeguardError(
            "This dataset is not eligible for "
            "strategy selection."
        )

    rows = dataset.get("rows")

    if not isinstance(rows, list):
        raise LearningDataSafeguardError(
            "Learning dataset rows must be a list."
        )

    for row in rows:
        validate_learning_row_for_selection(row)


def _canonical_json(
    value: Any,
) -> str:
    try:
        return json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise LearningDataSafeguardError(
            "Learning data cannot be canonically "
            "serialized for integrity checking."
        ) from exc


def _sha256_payload(
    value: Any,
) -> str:
    canonical = _canonical_json(
        value
    )

    return hashlib.sha256(
        canonical.encode("utf-8")
    ).hexdigest()


def fingerprint_learning_dataset(
    dataset: dict[str, Any],
) -> str:
    """Return an order-independent SHA-256 dataset fingerprint."""

    if not isinstance(dataset, dict):
        raise LearningDataSafeguardError(
            "Learning dataset must be a dictionary."
        )

    rows = dataset.get("rows")

    if not isinstance(rows, list):
        raise LearningDataSafeguardError(
            "Learning dataset rows must be a list."
        )

    metadata = dataset.get("metadata")

    if not isinstance(metadata, dict):
        raise LearningDataSafeguardError(
            "Learning dataset metadata must be a dictionary."
        )

    canonical_rows = sorted(
        (
            deepcopy(row)
            for row in rows
        ),
        key=_canonical_json,
    )

    payload = {
        "schema_version":
            dataset.get("schema_version"),
        "rows":
            canonical_rows,
        "metadata":
            deepcopy(metadata),
    }

    return _sha256_payload(
        payload
    )


def build_selection_dataset(
    dataset: dict[str, Any],
) -> dict[str, Any]:
    """Build the sanitized development-only strategy-selection view.

    Outcome labels remain available as learning targets, but only
    approved pre-entry information is exposed through ``features``.
    """

    assert_dataset_selection_eligible(
        dataset
    )

    rows = dataset.get("rows")

    if not isinstance(rows, list):
        raise LearningDataSafeguardError(
            "Learning dataset rows must be a list."
        )

    selection_rows: list[
        dict[str, Any]
    ] = []

    for row in rows:
        if not isinstance(row, dict):
            raise LearningDataSafeguardError(
                "Learning row must be a dictionary."
            )

        labels = row.get("labels")

        if not isinstance(labels, dict):
            raise LearningDataSafeguardError(
                "Learning row labels must be a dictionary."
            )

        selected_features = (
            selection_features_from_row(
                row
            )
        )

        selection_rows.append(
            {
                "schema_version":
                    row.get("schema_version"),
                "trade_id":
                    row.get("trade_id"),
                "strategy_version":
                    row.get("strategy_version"),
                "opened_at":
                    row.get("opened_at"),
                "features":
                    selected_features,
                "labels":
                    deepcopy(labels),
                "feature_availability": {
                    field: (
                        selected_features[
                            field
                        ]
                        is not None
                    )
                    for field
                    in LEARNING_SELECTION_FEATURES
                },
            }
        )

    source_metadata = dataset.get(
        "metadata"
    )

    if not isinstance(
        source_metadata,
        dict,
    ):
        raise LearningDataSafeguardError(
            "Learning dataset metadata is required."
        )

    return {
        "schema_version":
            dataset.get("schema_version"),
        "rows":
            selection_rows,
        "metadata": {
            "split_role":
                "development",
            "selection_eligible":
                True,
            "selection_view":
                True,
            "source_rows":
                len(rows),
            "rows":
                len(selection_rows),
            "holdout_start":
                source_metadata.get(
                    "holdout_start"
                ),
            "selection_features":
                list(
                    LEARNING_SELECTION_FEATURES
                ),
        },
    }


def build_purged_chronological_split(
    dataset: dict[str, Any],
    holdout_fraction: float = 0.20,
) -> dict[str, Any]:
    if not isinstance(dataset, dict):
        raise LearningDataSafeguardError(
            "Learning dataset must be a dictionary."
        )

    if (
        isinstance(holdout_fraction, bool)
        or not isinstance(
            holdout_fraction,
            (int, float),
        )
        or not math.isfinite(
            float(holdout_fraction)
        )
        or not 0.0 < float(holdout_fraction) < 1.0
    ):
        raise LearningDataSafeguardError(
            "holdout_fraction must be a finite "
            "number greater than 0 and less than 1."
        )

    rows = dataset.get("rows")

    if not isinstance(rows, list):
        raise LearningDataSafeguardError(
            "Learning dataset rows must be a list."
        )

    if len(rows) < 2:
        raise LearningDataSafeguardError(
            "At least two learning rows are required "
            "for a chronological split."
        )

    prepared: list[
        tuple[
            datetime,
            datetime,
            str,
            dict[str, Any],
        ]
    ] = []

    seen_trade_ids: set[str] = set()

    for row in rows:
        validate_learning_row_for_selection(row)

        trade_id_value = row.get("trade_id")

        if (
            trade_id_value is None
            or not str(trade_id_value).strip()
        ):
            raise LearningDataSafeguardError(
                "Every learning row must have a "
                "stable trade_id."
            )

        trade_id = str(trade_id_value)

        if trade_id in seen_trade_ids:
            raise LearningDataSafeguardError(
                f"Duplicate trade_id detected: {trade_id}"
            )

        seen_trade_ids.add(trade_id)

        opened_at = _parse_timestamp(
            row.get("opened_at"),
            "opened_at",
        )
        closed_at = _parse_timestamp(
            row.get("closed_at"),
            "closed_at",
        )

        if closed_at < opened_at:
            raise LearningDataSafeguardError(
                f"Trade {trade_id} closes before it opens."
            )

        prepared.append(
            (
                opened_at,
                closed_at,
                trade_id,
                row,
            )
        )

    prepared.sort(
        key=lambda item: (
            item[0],
            item[2],
        )
    )

    requested_holdout_rows = math.ceil(
        len(prepared)
        * float(holdout_fraction)
    )

    if requested_holdout_rows >= len(prepared):
        raise LearningDataSafeguardError(
            "Holdout size leaves no development data."
        )

    holdout_boundary_index = (
        len(prepared)
        - requested_holdout_rows
    )

    holdout_start_dt = prepared[
        holdout_boundary_index
    ][0]

    holdout_start = prepared[
        holdout_boundary_index
    ][3]["opened_at"]

    development_rows: list[
        dict[str, Any]
    ] = []
    holdout_rows: list[
        dict[str, Any]
    ] = []
    purged_trade_ids: list[str] = []

    for (
        opened_at,
        closed_at,
        trade_id,
        row,
    ) in prepared:
        if opened_at >= holdout_start_dt:
            holdout_rows.append(
                deepcopy(row)
            )
            continue

        # The final outcome was not known before the
        # holdout period began, so this row cannot be
        # used for development without future leakage.
        if closed_at >= holdout_start_dt:
            purged_trade_ids.append(
                trade_id
            )
            continue

        development_rows.append(
            deepcopy(row)
        )

    if not development_rows:
        raise LearningDataSafeguardError(
            "Purging leaves no development data."
        )

    if not holdout_rows:
        raise LearningDataSafeguardError(
            "Chronological split produced no holdout data."
        )

    source_metadata = dataset.get("metadata")

    if not isinstance(source_metadata, dict):
        source_metadata = {}

    development_metadata = deepcopy(
        source_metadata
    )
    development_metadata.update(
        {
            "split_role": "development",
            "selection_eligible": True,
            "rows": len(development_rows),
            "holdout_start": holdout_start,
        }
    )

    holdout_metadata = deepcopy(
        source_metadata
    )
    holdout_metadata.update(
        {
            "split_role": "holdout",
            "selection_eligible": False,
            "rows": len(holdout_rows),
            "holdout_start": holdout_start,
        }
    )

    split = {
        "safeguard_version":
            LEARNING_SAFEGUARD_VERSION,
        "dataset_schema_version":
            dataset.get("schema_version"),
        "development": {
            "schema_version":
                dataset.get("schema_version"),
            "rows": development_rows,
            "metadata": development_metadata,
        },
        "holdout": {
            "schema_version":
                dataset.get("schema_version"),
            "rows": holdout_rows,
            "metadata": holdout_metadata,
        },
        "metadata": {
            "input_rows": len(prepared),
            "development_rows":
                len(development_rows),
            "holdout_rows":
                len(holdout_rows),
            "requested_holdout_rows":
                requested_holdout_rows,
            "holdout_fraction":
                float(holdout_fraction),
            "holdout_start": holdout_start,
            "purged_overlap_rows":
                len(purged_trade_ids),
            "purged_trade_ids":
                purged_trade_ids,
        },
    }

    development_fingerprint = (
        fingerprint_learning_dataset(
            split["development"]
        )
    )

    holdout_fingerprint = (
        fingerprint_learning_dataset(
            split["holdout"]
        )
    )

    split_fingerprint = (
        _fingerprint_split(
            split,
            development_fingerprint,
            holdout_fingerprint,
        )
    )

    split["fingerprints"] = {
        "development":
            development_fingerprint,
        "holdout":
            holdout_fingerprint,
        "split":
            split_fingerprint,
    }

    return split


def _fingerprint_split(
    split: dict[str, Any],
    development_fingerprint: str,
    holdout_fingerprint: str,
) -> str:
    metadata = split.get("metadata")

    if not isinstance(metadata, dict):
        raise LearningDataSafeguardError(
            "Split metadata must be a dictionary."
        )

    payload = {
        "safeguard_version":
            split.get("safeguard_version"),
        "dataset_schema_version":
            split.get("dataset_schema_version"),
        "development_fingerprint":
            development_fingerprint,
        "holdout_fingerprint":
            holdout_fingerprint,
        "metadata":
            deepcopy(metadata),
    }

    return _sha256_payload(
        payload
    )


def _require_sha256_fingerprint(
    value: Any,
    field_name: str,
) -> str:
    if (
        not isinstance(value, str)
        or len(value) != 64
    ):
        raise LearningDataSafeguardError(
            f"{field_name} must be a SHA-256 fingerprint."
        )

    try:
        int(value, 16)
    except ValueError as exc:
        raise LearningDataSafeguardError(
            f"{field_name} must be a SHA-256 fingerprint."
        ) from exc

    return value.lower()


def assert_split_integrity(
    split: dict[str, Any],
    expected_split_fingerprint: str | None = None,
) -> None:
    """Verify that a learning split has not changed."""

    if not isinstance(split, dict):
        raise LearningDataSafeguardError(
            "Learning split must be a dictionary."
        )

    development = split.get(
        "development"
    )
    holdout = split.get(
        "holdout"
    )
    fingerprints = split.get(
        "fingerprints"
    )

    if not isinstance(development, dict):
        raise LearningDataSafeguardError(
            "Development split is missing."
        )

    if not isinstance(holdout, dict):
        raise LearningDataSafeguardError(
            "Holdout split is missing."
        )

    if not isinstance(fingerprints, dict):
        raise LearningDataSafeguardError(
            "Split fingerprints are missing."
        )

    if set(fingerprints) != {
        "development",
        "holdout",
        "split",
    }:
        raise LearningDataSafeguardError(
            "Split fingerprint set is invalid."
        )

    stored_development = (
        _require_sha256_fingerprint(
            fingerprints.get(
                "development"
            ),
            "development fingerprint",
        )
    )

    stored_holdout = (
        _require_sha256_fingerprint(
            fingerprints.get(
                "holdout"
            ),
            "holdout fingerprint",
        )
    )

    stored_split = (
        _require_sha256_fingerprint(
            fingerprints.get("split"),
            "split fingerprint",
        )
    )

    actual_development = (
        fingerprint_learning_dataset(
            development
        )
    )

    actual_holdout = (
        fingerprint_learning_dataset(
            holdout
        )
    )

    if (
        actual_development
        != stored_development
    ):
        raise LearningDataSafeguardError(
            "Development split integrity check failed."
        )

    if actual_holdout != stored_holdout:
        raise LearningDataSafeguardError(
            "Holdout split integrity check failed."
        )

    actual_split = _fingerprint_split(
        split,
        actual_development,
        actual_holdout,
    )

    if actual_split != stored_split:
        raise LearningDataSafeguardError(
            "Learning split integrity check failed."
        )

    if expected_split_fingerprint is not None:
        expected = (
            _require_sha256_fingerprint(
                expected_split_fingerprint,
                "expected split fingerprint",
            )
        )

        if actual_split != expected:
            raise LearningDataSafeguardError(
                "Learning split does not match "
                "the pinned fingerprint."
            )
