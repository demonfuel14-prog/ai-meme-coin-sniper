from __future__ import annotations

import copy
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from python.learning_dataset import (
    build_learning_dataset,
)

from python.learning_safeguards import (
    LearningDataSafeguardError,
    assert_split_integrity,
    build_purged_chronological_split,
    build_selection_dataset,
    fingerprint_learning_dataset,
)

from python.storage_paths import data_path


VERSION = (
    "phase24_walk_forward_overfitting_protection_v1"
)

PAPER_HISTORY_PATH = data_path(
    "paper_trade_history.json"
)

OUTER_SEALED_FORWARD_FRACTION = 0.20
INNER_VALIDATION_FRACTION = 0.25

MIN_DEVELOPMENT_ROWS = 30
MIN_VALIDATION_ROWS = 15
MIN_SEALED_FORWARD_ROWS = 15

RESEARCH_ONLY = True
SIMULATION_ONLY = True

DEVELOPMENT_ONLY_SELECTION = True
VALIDATION_SELECTION_ALLOWED = False
SEALED_FORWARD_SELECTION_ALLOWED = False
SEALED_FORWARD_TUNING_ALLOWED = False
SEALED_FORWARD_PERFORMANCE_EXPOSED = False
SEALED_FORWARD_OPENED = False

CONTROLS_PRODUCTION_ENTRIES = False
CONTROLS_PRODUCTION_POSITION_SIZE = False
CONTROLS_PRODUCTION_EXITS = False

PRODUCTION_CHAMPION_MUTATION_ALLOWED = False
AUTOMATIC_PRODUCTION_PROMOTION_ALLOWED = False
LIVE_EXECUTION_ALLOWED = False


def _load_closed_trades(
    path: Path,
) -> list[dict[str, Any]]:
    try:
        payload = json.loads(
            Path(path).read_text(
                encoding="utf-8"
            )
        )

    except (
        OSError,
        json.JSONDecodeError,
    ):
        return []

    if not isinstance(payload, dict):
        return []

    return [
        trade
        for trade in payload.get(
            "closed_trades",
            [],
        )
        if (
            isinstance(trade, dict)
            and trade.get("status")
            == "closed"
        )
    ]


def _rows(
    dataset: dict[str, Any],
) -> list[dict[str, Any]]:
    value = dataset.get("rows")

    if not isinstance(value, list):
        return []

    return [
        row
        for row in value
        if isinstance(row, dict)
    ]


def _trade_ids(
    dataset: dict[str, Any],
) -> set[str]:
    return {
        str(row["trade_id"])
        for row in _rows(dataset)
        if row.get("trade_id")
        not in (
            None,
            "",
        )
    }


def _parse_time(
    value: Any,
) -> datetime | None:
    if not isinstance(value, str):
        return None

    try:
        return datetime.fromisoformat(
            value.replace(
                "Z",
                "+00:00",
            )
        )
    except ValueError:
        return None


def _time_manifest(
    dataset: dict[str, Any],
) -> dict[str, Any]:
    rows = _rows(dataset)

    times = [
        _parse_time(
            row.get("opened_at")
        )
        for row in rows
    ]

    times = [
        value
        for value in times
        if value is not None
    ]

    if not times:
        return {
            "first_opened_at": None,
            "last_opened_at": None,
        }

    return {
        "first_opened_at":
            min(times).isoformat(),
        "last_opened_at":
            max(times).isoformat(),
    }


def _partition_manifest(
    dataset: dict[str, Any],
) -> dict[str, Any]:
    rows = _rows(dataset)

    return {
        "rows": len(rows),
        "fingerprint":
            fingerprint_learning_dataset(
                dataset
            ),
        **_time_manifest(dataset),
    }


def _assert_disjoint(
    development:
        dict[str, Any],
    validation:
        dict[str, Any],
    sealed_forward:
        dict[str, Any],
) -> None:
    development_ids = (
        _trade_ids(development)
    )

    validation_ids = (
        _trade_ids(validation)
    )

    sealed_ids = (
        _trade_ids(sealed_forward)
    )

    if (
        development_ids
        & validation_ids
    ):
        raise LearningDataSafeguardError(
            "Development and validation "
            "trade IDs overlap."
        )

    if (
        development_ids
        & sealed_ids
    ):
        raise LearningDataSafeguardError(
            "Development and sealed-forward "
            "trade IDs overlap."
        )

    if (
        validation_ids
        & sealed_ids
    ):
        raise LearningDataSafeguardError(
            "Validation and sealed-forward "
            "trade IDs overlap."
        )


def _assert_chronological_order(
    development:
        dict[str, Any],
    validation:
        dict[str, Any],
    sealed_forward:
        dict[str, Any],
) -> None:
    development_times = [
        _parse_time(
            row.get("opened_at")
        )
        for row in _rows(
            development
        )
    ]

    validation_times = [
        _parse_time(
            row.get("opened_at")
        )
        for row in _rows(
            validation
        )
    ]

    forward_times = [
        _parse_time(
            row.get("opened_at")
        )
        for row in _rows(
            sealed_forward
        )
    ]

    development_times = [
        value
        for value in development_times
        if value is not None
    ]

    validation_times = [
        value
        for value in validation_times
        if value is not None
    ]

    forward_times = [
        value
        for value in forward_times
        if value is not None
    ]

    if (
        development_times
        and validation_times
        and max(development_times)
        >= min(validation_times)
    ):
        raise LearningDataSafeguardError(
            "Development is not strictly "
            "earlier than validation."
        )

    if (
        validation_times
        and forward_times
        and max(validation_times)
        >= min(forward_times)
    ):
        raise LearningDataSafeguardError(
            "Validation is not strictly "
            "earlier than sealed forward."
        )


def _build_walk_forward_partition(
    dataset: dict[str, Any],
) -> dict[str, Any]:
    # Outer split:
    #
    #   historical evidence
    #       |
    #       +-- pre-forward research evidence
    #       |
    #       +-- sealed forward evidence
    #
    # The outer holdout is never used for
    # candidate selection or parameter tuning.

    outer = (
        build_purged_chronological_split(
            copy.deepcopy(dataset),
            holdout_fraction=(
                OUTER_SEALED_FORWARD_FRACTION
            ),
        )
    )

    assert_split_integrity(
        outer
    )

    pre_forward = outer[
        "development"
    ]

    sealed_forward = outer[
        "holdout"
    ]

    # Inner split:
    #
    #   pre-forward evidence
    #       |
    #       +-- development
    #       |
    #       +-- validation
    #
    # Only the development partition may
    # become a strategy-selection view.

    inner = (
        build_purged_chronological_split(
            copy.deepcopy(
                pre_forward
            ),
            holdout_fraction=(
                INNER_VALIDATION_FRACTION
            ),
        )
    )

    assert_split_integrity(
        inner
    )

    development = inner[
        "development"
    ]

    validation = inner[
        "holdout"
    ]

    _assert_disjoint(
        development,
        validation,
        sealed_forward,
    )

    _assert_chronological_order(
        development,
        validation,
        sealed_forward,
    )

    development_selection = (
        build_selection_dataset(
            copy.deepcopy(
                development
            )
        )
    )

    return {
        "development":
            development,
        "validation":
            validation,
        "sealed_forward":
            sealed_forward,
        "development_selection":
            development_selection,
        "outer_split":
            outer,
        "inner_split":
            inner,
    }


def build_research_protocol(
    dataset: dict[str, Any],
) -> dict[str, Any]:
    partition = (
        _build_walk_forward_partition(
            dataset
        )
    )

    development = partition[
        "development"
    ]

    validation = partition[
        "validation"
    ]

    sealed_forward = partition[
        "sealed_forward"
    ]

    selection = partition[
        "development_selection"
    ]

    development_count = len(
        _rows(development)
    )

    validation_count = len(
        _rows(validation)
    )

    forward_count = len(
        _rows(sealed_forward)
    )

    blocking_reasons = []

    if (
        development_count
        < MIN_DEVELOPMENT_ROWS
    ):
        blocking_reasons.append(
            "minimum_development_rows"
        )

    if (
        validation_count
        < MIN_VALIDATION_ROWS
    ):
        blocking_reasons.append(
            "minimum_validation_rows"
        )

    if (
        forward_count
        < MIN_SEALED_FORWARD_ROWS
    ):
        blocking_reasons.append(
            "minimum_sealed_forward_rows"
        )

    validation_ready = (
        development_count
        >= MIN_DEVELOPMENT_ROWS
        and validation_count
        >= MIN_VALIDATION_ROWS
    )

    unseen_evidence_sufficient = (
        forward_count
        >= MIN_SEALED_FORWARD_ROWS
    )

    selection_metadata = (
        selection.get(
            "metadata",
            {}
        )
    )

    if (
        selection_metadata.get(
            "selection_view"
        )
        is not True
    ):
        raise LearningDataSafeguardError(
            "Development selection view "
            "was not sanitized."
        )

    # Important:
    # The sealed-forward dataset itself is
    # intentionally not returned by this
    # public research protocol.
    #
    # Only its count, time boundary, and
    # fingerprint are exposed.

    return {
        "version": VERSION,
        "status": (
            "READY"
            if not blocking_reasons
            else "COLLECTING"
        ),
        "research_only":
            RESEARCH_ONLY,
        "simulation_only":
            SIMULATION_ONLY,

        "development_only_selection":
            DEVELOPMENT_ONLY_SELECTION,

        "validation_selection_allowed":
            VALIDATION_SELECTION_ALLOWED,

        "sealed_forward_selection_allowed":
            SEALED_FORWARD_SELECTION_ALLOWED,

        "sealed_forward_tuning_allowed":
            SEALED_FORWARD_TUNING_ALLOWED,

        "sealed_forward_performance_exposed":
            SEALED_FORWARD_PERFORMANCE_EXPOSED,

        "sealed_forward_opened":
            SEALED_FORWARD_OPENED,

        "controls_production_entries":
            CONTROLS_PRODUCTION_ENTRIES,

        "controls_production_position_size":
            CONTROLS_PRODUCTION_POSITION_SIZE,

        "controls_production_exits":
            CONTROLS_PRODUCTION_EXITS,

        "production_champion_mutation_allowed":
            PRODUCTION_CHAMPION_MUTATION_ALLOWED,

        "automatic_production_promotion_allowed":
            AUTOMATIC_PRODUCTION_PROMOTION_ALLOWED,

        "live_execution_allowed":
            LIVE_EXECUTION_ALLOWED,

        "validation_ready":
            validation_ready,

        "unseen_evidence_sufficient":
            unseen_evidence_sufficient,

        "blocking_reasons":
            blocking_reasons,

        "minimums": {
            "development_rows":
                MIN_DEVELOPMENT_ROWS,
            "validation_rows":
                MIN_VALIDATION_ROWS,
            "sealed_forward_rows":
                MIN_SEALED_FORWARD_ROWS,
        },

        "development":
            _partition_manifest(
                development
            ),

        "validation":
            _partition_manifest(
                validation
            ),

        "sealed_forward_manifest":
            _partition_manifest(
                sealed_forward
            ),

        "development_selection": {
            "rows":
                len(
                    _rows(selection)
                ),
            "selection_view":
                selection_metadata.get(
                    "selection_view"
                ),
            "fingerprint":
                fingerprint_learning_dataset(
                    selection
                ),
        },

        "protocol": {
            "stage_1":
                "DEVELOPMENT_ONLY_SELECTION",
            "stage_2":
                "VALIDATION_EVALUATION_ONLY",
            "stage_3":
                "SEALED_FORWARD_UNSEEN_EVIDENCE",
            "validation_can_select_parameters":
                False,
            "validation_can_auto_promote":
                False,
            "sealed_forward_can_select_parameters":
                False,
            "sealed_forward_can_tune_parameters":
                False,
            "sealed_forward_results_exposed":
                False,
            "promotion_remains_manual":
                True,
        },
    }


def status(
    paper_history_path:
        Path = PAPER_HISTORY_PATH,
) -> dict[str, Any]:
    closed_trades = (
        _load_closed_trades(
            paper_history_path
        )
    )

    dataset = build_learning_dataset(
        copy.deepcopy(
            closed_trades
        )
    )

    usable_rows = len(
        _rows(dataset)
    )

    if usable_rows < 3:
        return {
            "version": VERSION,
            "status": "COLLECTING",
            "research_only":
                RESEARCH_ONLY,
            "simulation_only":
                SIMULATION_ONLY,
            "validation_ready":
                False,
            "unseen_evidence_sufficient":
                False,
            "closed_trades":
                len(closed_trades),
            "usable_learning_rows":
                usable_rows,
            "blocking_reasons": [
                "insufficient_rows_for_three_way_split"
            ],
            "development": {
                "rows": 0,
            },
            "validation": {
                "rows": 0,
            },
            "sealed_forward_manifest": {
                "rows": 0,
            },
            "development_only_selection":
                True,
            "validation_selection_allowed":
                False,
            "sealed_forward_selection_allowed":
                False,
            "sealed_forward_tuning_allowed":
                False,
            "sealed_forward_performance_exposed":
                False,
            "sealed_forward_opened":
                False,
            "production_champion_mutation_allowed":
                False,
            "automatic_production_promotion_allowed":
                False,
            "live_execution_allowed":
                False,
        }

    try:
        result = (
            build_research_protocol(
                dataset
            )
        )

    except (
        LearningDataSafeguardError,
        ValueError,
        TypeError,
    ) as error:
        return {
            "version": VERSION,
            "status": "BLOCKED",
            "research_only":
                RESEARCH_ONLY,
            "simulation_only":
                SIMULATION_ONLY,
            "validation_ready":
                False,
            "unseen_evidence_sufficient":
                False,
            "closed_trades":
                len(closed_trades),
            "usable_learning_rows":
                usable_rows,
            "blocking_reasons": [
                "learning_safeguard_failure"
            ],
            "safeguard_error":
                (
                    f"{type(error).__name__}: "
                    f"{error}"
                ),
            "development_only_selection":
                True,
            "validation_selection_allowed":
                False,
            "sealed_forward_selection_allowed":
                False,
            "sealed_forward_tuning_allowed":
                False,
            "sealed_forward_performance_exposed":
                False,
            "sealed_forward_opened":
                False,
            "production_champion_mutation_allowed":
                False,
            "automatic_production_promotion_allowed":
                False,
            "live_execution_allowed":
                False,
        }

    result["closed_trades"] = (
        len(closed_trades)
    )

    result["usable_learning_rows"] = (
        usable_rows
    )

    return result
