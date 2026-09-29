from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tempfile
from typing import Any

from python.champion_config_store import (
    ChampionConfigStoreError,
    validate_champion_config,
)
from python.experiment_contract import (
    ACTIVE_TEST_STATUSES,
    PROPOSAL_STATUS_TESTING,
    TEST_STATUS_DECIDED,
    TEST_STATUS_STALE_CHAMPION,
    is_valid_test_transition,
)
from python.proposal_staleness import (
    PROPOSAL_STATUS_STALE_CHAMPION,
)
from python.storage_paths import data_path


EXPERIMENT_STALENESS_VERSION = "experiment_staleness_v1"
STALE_REASON_CHAMPION_PROMOTED = "champion_promoted"

CHALLENGER_TEST_STATE_PATH = data_path(
    "challenger_test_state.json"
)

PROPOSAL_HISTORY_PATH = data_path(
    "strategy_proposal_history.json"
)


class ExperimentStalenessError(RuntimeError):
    """Raised when stale experiment reconciliation is unsafe."""


def _now() -> str:
    return datetime.now(
        timezone.utc
    ).isoformat()


def _load_json(
    path: Path,
    default: Any,
) -> Any:
    path = Path(path)

    if not path.exists():
        return deepcopy(default)

    try:
        with path.open(
            "r",
            encoding="utf-8",
        ) as file:
            return json.load(file)

    except (
        OSError,
        json.JSONDecodeError,
    ) as exc:
        raise ExperimentStalenessError(
            f"Could not load persisted JSON: {path}"
        ) from exc


def _atomic_write_json(
    path: Path,
    value: Any,
) -> None:
    path = Path(path)

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temp_path: Path | None = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temp_file:
            temp_path = Path(
                temp_file.name
            )

            json.dump(
                value,
                temp_file,
                indent=2,
                sort_keys=True,
                allow_nan=False,
            )

            temp_file.write("\n")
            temp_file.flush()

            os.fsync(
                temp_file.fileno()
            )

        with temp_path.open(
            "r",
            encoding="utf-8",
        ) as staged_file:
            staged = json.load(
                staged_file
            )

        if staged != value:
            raise ExperimentStalenessError(
                "Staged stale experiment "
                "data failed verification."
            )

        os.replace(
            temp_path,
            path,
        )

        temp_path = None

        if (
            _load_json(
                path,
                None,
            )
            != value
        ):
            raise ExperimentStalenessError(
                "Persisted stale experiment "
                "data failed verification."
            )

    except ExperimentStalenessError:
        raise

    except (
        OSError,
        TypeError,
        ValueError,
        json.JSONDecodeError,
    ) as exc:
        raise ExperimentStalenessError(
            "Could not persist stale "
            f"experiment data: {path}"
        ) from exc

    finally:
        if (
            temp_path is not None
            and temp_path.exists()
        ):
            try:
                temp_path.unlink()
            except OSError:
                pass


def _validated_champion(
    current_champion: dict[str, Any],
) -> dict[str, Any]:
    if not isinstance(
        current_champion,
        dict,
    ):
        raise ExperimentStalenessError(
            "current_champion must be "
            "a mapping."
        )

    champion = deepcopy(
        current_champion
    )

    try:
        validate_champion_config(
            champion
        )

    except ChampionConfigStoreError as exc:
        raise ExperimentStalenessError(
            "Canonical Champion is invalid."
        ) from exc

    return champion


def _load_history(
    path: Path,
) -> list[dict[str, Any]]:
    history = _load_json(
        path,
        [],
    )

    if not isinstance(
        history,
        list,
    ):
        raise ExperimentStalenessError(
            "Proposal history must be a list."
        )

    if not all(
        isinstance(
            item,
            dict,
        )
        for item in history
    ):
        raise ExperimentStalenessError(
            "Proposal history contains "
            "a non-object record."
        )

    return history


def _validate_stale_metadata(
    record: dict[str, Any],
    champion_version: str,
    label: str,
) -> None:
    if (
        record.get(
            "stale_reason"
        )
        != STALE_REASON_CHAMPION_PROMOTED
    ):
        raise ExperimentStalenessError(
            f"{label} has invalid stale_reason."
        )

    if (
        record.get(
            "superseded_by_champion_version"
        )
        != champion_version
    ):
        raise ExperimentStalenessError(
            f"{label} stale Champion metadata "
            "conflicts with the canonical Champion."
        )

    stale_at = record.get(
        "stale_at"
    )

    if (
        not isinstance(
            stale_at,
            str,
        )
        or not stale_at.strip()
    ):
        raise ExperimentStalenessError(
            f"{label} is missing stale_at."
        )


def _result(
    champion_version: str,
    *,
    state_present: bool,
    experiment_changed: bool,
    proposal_changed: bool,
    stale_experiment: bool,
    decided_experiment_preserved: bool,
) -> dict[str, Any]:
    return {
        "experiment_staleness_version": (
            EXPERIMENT_STALENESS_VERSION
        ),
        "current_champion_version": (
            champion_version
        ),
        "state_present": state_present,
        "experiment_changed": (
            experiment_changed
        ),
        "proposal_changed": (
            proposal_changed
        ),
        "stale_experiment": (
            stale_experiment
        ),
        "decided_experiment_preserved": (
            decided_experiment_preserved
        ),
        "champion_mutation_performed": False,
        "transaction_executed": False,
        "automatic_champion_promotion_allowed": False,
        "unattended_promotion_allowed": False,
        "real_money_execution_allowed": False,
        "automatic_rollback_allowed": False,
    }


def reconcile_stale_active_experiment_after_promotion(
    *,
    current_champion: dict[str, Any],
    promoted_proposal_id: str,
    challenger_test_state_path: Path = (
        CHALLENGER_TEST_STATE_PATH
    ),
    proposal_history_path: Path = (
        PROPOSAL_HISTORY_PATH
    ),
) -> dict[str, Any]:
    """Invalidate an experiment whose Champion baseline was superseded."""

    champion = _validated_champion(
        current_champion
    )

    champion_version = champion[
        "champion_version"
    ]

    if (
        not isinstance(
            promoted_proposal_id,
            str,
        )
        or not promoted_proposal_id.strip()
    ):
        raise ExperimentStalenessError(
            "promoted_proposal_id must be "
            "a non-empty string."
        )

    state_path = Path(
        challenger_test_state_path
    )

    history_path = Path(
        proposal_history_path
    )

    state = _load_json(
        state_path,
        None,
    )

    history = _load_history(
        history_path
    )

    stale_testing = [
        proposal
        for proposal in history
        if (
            proposal.get("status")
            == PROPOSAL_STATUS_TESTING
            and proposal.get(
                "champion_version"
            )
            != champion_version
        )
    ]

    if state is None:
        if stale_testing:
            raise ExperimentStalenessError(
                "A stale TESTING proposal exists "
                "without its Challenger "
                "experiment state."
            )

        return _result(
            champion_version,
            state_present=False,
            experiment_changed=False,
            proposal_changed=False,
            stale_experiment=False,
            decided_experiment_preserved=False,
        )

    if not isinstance(
        state,
        dict,
    ):
        raise ExperimentStalenessError(
            "Challenger experiment state "
            "must be an object."
        )

    status = state.get(
        "status"
    )

    if status == TEST_STATUS_DECIDED:
        if stale_testing:
            raise ExperimentStalenessError(
                "A stale TESTING proposal "
                "conflicts with terminal "
                "Challenger state."
            )

        return _result(
            champion_version,
            state_present=True,
            experiment_changed=False,
            proposal_changed=False,
            stale_experiment=False,
            decided_experiment_preserved=True,
        )

    allowed_statuses = (
        set(
            ACTIVE_TEST_STATUSES
        )
        | {
            TEST_STATUS_STALE_CHAMPION
        }
    )

    if status not in allowed_statuses:
        raise ExperimentStalenessError(
            "Challenger experiment has "
            f"unsupported status: {status!r}."
        )

    state_champion_version = (
        state.get(
            "champion_version"
        )
    )

    if (
        not isinstance(
            state_champion_version,
            str,
        )
        or not state_champion_version.strip()
    ):
        raise ExperimentStalenessError(
            "Challenger experiment is "
            "missing champion_version."
        )

    if (
        status in ACTIVE_TEST_STATUSES
        and state_champion_version
        == champion_version
    ):
        if stale_testing:
            raise ExperimentStalenessError(
                "A stale TESTING proposal "
                "conflicts with the current "
                "Challenger experiment."
            )

        return _result(
            champion_version,
            state_present=True,
            experiment_changed=False,
            proposal_changed=False,
            stale_experiment=False,
            decided_experiment_preserved=False,
        )

    proposal_id = state.get(
        "proposal_id"
    )

    if (
        not isinstance(
            proposal_id,
            str,
        )
        or not proposal_id.strip()
    ):
        raise ExperimentStalenessError(
            "Stale Challenger experiment "
            "is missing proposal_id."
        )

    if (
        status in ACTIVE_TEST_STATUSES
        and proposal_id
        == promoted_proposal_id
    ):
        raise ExperimentStalenessError(
            "Promoted proposal cannot still "
            "own an active Challenger experiment."
        )

    matches = [
        proposal
        for proposal in history
        if proposal.get(
            "proposal_id"
        )
        == proposal_id
    ]

    if len(matches) != 1:
        raise ExperimentStalenessError(
            "Stale Challenger experiment "
            "must map to exactly one proposal."
        )

    proposal = matches[0]

    proposal_status = proposal.get(
        "status"
    )

    if proposal_status not in {
        PROPOSAL_STATUS_TESTING,
        PROPOSAL_STATUS_STALE_CHAMPION,
    }:
        raise ExperimentStalenessError(
            "Stale Challenger experiment "
            "proposal is not TESTING or "
            "STALE_CHAMPION."
        )

    if (
        proposal.get(
            "champion_version"
        )
        != state_champion_version
    ):
        raise ExperimentStalenessError(
            "Experiment/proposal Champion "
            "baseline mismatch."
        )

    if (
        proposal.get(
            "test_id"
        )
        != state.get(
            "test_id"
        )
    ):
        raise ExperimentStalenessError(
            "Experiment/proposal test "
            "identity mismatch."
        )

    if (
        state_champion_version
        == champion_version
    ):
        raise ExperimentStalenessError(
            "STALE_CHAMPION experiment "
            "metadata cannot point at "
            "the current Champion."
        )

    if (
        status
        == TEST_STATUS_STALE_CHAMPION
    ):
        _validate_stale_metadata(
            state,
            champion_version,
            "Challenger experiment",
        )

    elif not is_valid_test_transition(
        status,
        TEST_STATUS_STALE_CHAMPION,
    ):
        raise ExperimentStalenessError(
            "Challenger experiment cannot "
            "transition to STALE_CHAMPION."
        )

    if (
        proposal_status
        == PROPOSAL_STATUS_STALE_CHAMPION
    ):
        _validate_stale_metadata(
            proposal,
            champion_version,
            "Challenger proposal",
        )

    if (
        status
        == TEST_STATUS_STALE_CHAMPION
    ):
        stale_at = state[
            "stale_at"
        ]

    elif (
        proposal_status
        == PROPOSAL_STATUS_STALE_CHAMPION
    ):
        stale_at = proposal[
            "stale_at"
        ]

    else:
        stale_at = _now()

    updated_state = deepcopy(
        state
    )

    updated_state.update(
        {
            "status": (
                TEST_STATUS_STALE_CHAMPION
            ),
            "stale_reason": (
                STALE_REASON_CHAMPION_PROMOTED
            ),
            "superseded_by_champion_version": (
                champion_version
            ),
            "stale_at": stale_at,
            "automatic_promotion_allowed": False,
        }
    )

    updated_history = deepcopy(
        history
    )

    proposal_index = next(
        index
        for index, item
        in enumerate(
            updated_history
        )
        if item.get(
            "proposal_id"
        )
        == proposal_id
    )

    updated_history[
        proposal_index
    ].update(
        {
            "status": (
                PROPOSAL_STATUS_STALE_CHAMPION
            ),
            "stale_reason": (
                STALE_REASON_CHAMPION_PROMOTED
            ),
            "superseded_by_champion_version": (
                champion_version
            ),
            "stale_at": stale_at,
            "automatic_promotion_allowed": False,
        }
    )

    experiment_changed = (
        updated_state
        != state
    )

    proposal_changed = (
        updated_history
        != history
    )

    # Persist terminal state first. If a crash
    # occurs between writes, stale runtime work
    # is already blocked and retry repairs the
    # proposal idempotently.
    if experiment_changed:
        _atomic_write_json(
            state_path,
            updated_state,
        )

    if proposal_changed:
        _atomic_write_json(
            history_path,
            updated_history,
        )

    return _result(
        champion_version,
        state_present=True,
        experiment_changed=experiment_changed,
        proposal_changed=proposal_changed,
        stale_experiment=True,
        decided_experiment_preserved=False,
    )
