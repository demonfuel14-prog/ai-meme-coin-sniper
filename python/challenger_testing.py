from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from python.experiment_decision import (
    evaluate_final_experiment_decision,
)

from python.experiment_evidence_requirements import (
    assess_experiment_evidence_requirements,
)

from python.experiment_metrics import (
    calculate_experiment_metrics,
)

from python.experiment_queue import (
    build_experiment_queue,
)

from python.experiment_rejection_rules import (
    evaluate_experiment_rejection_rules,
)

from python.experiment_evidence import (
    calculate_experiment_evidence,
)

from python.experiment_contract import (
    ACTIVE_TEST_STATUSES,
    AUTOMATIC_PROMOTION_ALLOWED,
    DECISION_ACCEPTED,
    DECISION_REJECTED,
    PROPOSAL_STATUS_PROPOSED,
    PROPOSAL_STATUS_TESTING,
    TEST_STATUS_DECIDED,
    TEST_STATUS_EVALUATION_READY,
    TEST_STATUS_TESTING,
    promotion_status_for_decision,
    proposal_status_for_decision,
    DECISION_PENDING,
    TEST_STATUS_DRAINING,
)

from python.execution_simulator import (
    get_execution_model_config,
)

from python.storage_paths import (
    data_path,
    ensure_data_subdir,
)
from python.champion_config_store import load_champion_config

EXPERIMENT_HISTORY_PATH = data_path(
    "experiment_history.json"
)

PROPOSAL_HISTORY_PATH = data_path(
    "strategy_proposal_history.json"
)

CHALLENGER_TEST_STATE_PATH = data_path(
    "challenger_test_state.json"
)

CHALLENGER_OBSERVATION_DIR = ensure_data_subdir(
    "challenger_observations"
)

CHALLENGER_TEST_RESULTS_DIR = ensure_data_subdir(
    "challenger_test_results"
)

MIN_TEST_OBSERVATIONS = 100

def _safe_float(
    value: Any,
    default: float = 0.0,
) -> float:
    try:
        if value is None:
            return default

        return float(value)

    except (TypeError, ValueError):
        return default

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()

class ChallengerExperimentPersistenceError(RuntimeError):
    """Raised when experiment JSON cannot be safely persisted."""

class ChallengerExperimentRecoveryError(RuntimeError):
    """Raised when experiment state cannot be safely recovered."""


def _load_json(
    path: Path,
    default: Any,
) -> Any:
    if not path.exists():
        return default

    try:
        with path.open(
            "r",
            encoding="utf-8",
        ) as file:
            return json.load(file)
    except (OSError, json.JSONDecodeError):
        return default


def _save_json(
    path: Path,
    data: Any,
) -> None:
    temp_path: Path | None = None

    try:
        path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as file:
            temp_path = Path(file.name)

            json.dump(
                data,
                file,
                indent=2,
                allow_nan=False,
            )

            file.write("\n")
            file.flush()

            os.fsync(
                file.fileno()
            )

        os.replace(
            temp_path,
            path,
        )

    except (
        OSError,
        TypeError,
        ValueError,
    ) as error:
        if temp_path is not None:
            try:
                temp_path.unlink(
                    missing_ok=True
                )
            except OSError:
                pass

        raise ChallengerExperimentPersistenceError(
            "Could not safely persist Challenger "
            f"experiment JSON: {path}"
        ) from error


def load_challenger_test_state(
) -> dict[str, Any] | None:
    state = _load_json(
        CHALLENGER_TEST_STATE_PATH,
        None,
    )

    if not isinstance(state, dict):
        return None

    return state

def get_challenger_paper_history_path(
    test_id: str,
) -> Path:
    safe_test_id = "".join(
        character
        for character in test_id
        if character.isalnum()
        or character in {"_", "-"}
    )

    if not safe_test_id:
        raise ValueError(
            "Challenger test ID is invalid."
        )

    return data_path(
        f"{safe_test_id}_paper_trade_history.json"
    )

def get_test_champion_paper_history_path(
    test_id: str,
) -> Path:
    safe_test_id = "".join(
        character
        for character in test_id
        if character.isalnum()
        or character in {"_", "-"}
    )

    if not safe_test_id:
        raise ValueError(
            "Challenger test ID is invalid."
        )

    return data_path(
        f"{safe_test_id}_champion_paper_trade_history.json"
    )

def get_challenger_observation_path(
    test_id: str,
) -> Path:
    safe_test_id = "".join(
        character
        for character in test_id
        if character.isalnum()
        or character in {"_", "-"}
    )

    if not safe_test_id:
        raise ValueError(
            "Challenger test ID is invalid."
        )

    return (
        CHALLENGER_OBSERVATION_DIR
        / f"{safe_test_id}_observations.json"
    )

def get_challenger_test_result_path(
    test_id: str,
) -> Path:
    safe_test_id = "".join(
        character
        for character in test_id
        if character.isalnum()
        or character in {"_", "-"}
    )

    if not safe_test_id:
        raise ValueError(
            "Challenger test ID is invalid."
        )

    return (
        CHALLENGER_TEST_RESULTS_DIR
        / f"{safe_test_id}_result.json"
    )

def finalize_challenger_test_if_ready(
    test_champion_summary: dict[str, Any],
    challenger_summary: dict[str, Any],
) -> dict[str, Any] | None:
    state = load_challenger_test_state()
    validate_champion_baseline_snapshot(
        state
    )


    if state is None:
        return None

    if state.get("status") != TEST_STATUS_DRAINING:
        return None

    if not state.get("ready_for_evaluation", False):
        return None

    if not state.get("drain_complete", False):
        return None

    evidence_requirements = (
        assess_experiment_evidence_requirements(
            observations=int(
                state.get(
                    "observations",
                    0,
                )
            ),
            observation_sample_frozen=bool(
                state.get(
                    "observation_sample_frozen",
                    False,
                )
            ),
            drain_complete=bool(
                state.get(
                    "drain_complete",
                    False,
                )
            ),
            champion_summary=(
                test_champion_summary
            ),
            challenger_summary=(
                challenger_summary
            ),
        )
    )

    state["evidence_requirements"] = (
        evidence_requirements
    )

    state["evidence_ready_for_evaluation"] = (
        evidence_requirements["ready"]
    )

    state["automatic_promotion_allowed"] = False

    _save_json(
        CHALLENGER_TEST_STATE_PATH,
        state,
    )

    if not evidence_requirements["ready"]:
        return None

    test_id = state.get("test_id")

    if not test_id:
        raise ValueError(
            "Challenger test is missing test_id."
        )

    result_path = (
        get_challenger_test_result_path(
            str(test_id)
        )
    )

    existing_result = _load_json(
        result_path,
        None,
    )

    if isinstance(existing_result, dict):
        state["status"] = TEST_STATUS_EVALUATION_READY
        state["final_result_path"] = str(
            result_path
        )
        state["final_result_created_at"] = (
            existing_result.get(
                "finalized_at"
            )
        )
        state["automatic_promotion_allowed"] = False

        _save_json(
            CHALLENGER_TEST_STATE_PATH,
            state,
        )

        return existing_result

    comparison = (
        compare_final_test_performance(
            test_champion_summary,
            challenger_summary,
        )
    )

    finalized_at = _now()

    result = {
        "result_version": 1,
        "test_id": test_id,
        "proposal_id": state.get(
            "proposal_id"
        ),
        "finalized_at": finalized_at,
        "status": TEST_STATUS_EVALUATION_READY,
        "decision": DECISION_PENDING,
        "automatic_promotion_allowed": False,
        "evidence_requirements": (
            evidence_requirements
        ),
        "comparison": comparison,
        "fair_comparison": state.get(
            "fair_comparison",
            False,
        ),
        "champion_version": state.get(
            "champion_version"
        ),
        "challenger_version": state.get(
            "challenger_version"
        ),
        "champion_parameters": state.get(
            "champion_parameters",
            {},
        ),
        "challenger_parameters": state.get(
            "challenger_parameters",
            {},
        ),
        "observation_sample": {
            "observations": state.get(
                "observations",
                0,
            ),
            "minimum_observations": state.get(
                "minimum_observations",
                MIN_TEST_OBSERVATIONS,
            ),
            "champion_passes": state.get(
                "champion_passes",
                0,
            ),
            "challenger_passes": state.get(
                "challenger_passes",
                0,
            ),
            "agreements": state.get(
                "agreements",
                0,
            ),
            "differences": state.get(
                "differences",
                0,
            ),
            "collection_completed_at": (
                state.get(
                    "observation_collection_completed_at"
                )
            ),
            "sample_frozen": state.get(
                "observation_sample_frozen",
                False,
            ),
        },
        "draining": {
            "started_at": state.get(
                "draining_started_at"
            ),
            "completed_at": state.get(
                "draining_completed_at"
            ),
            "champion_open_positions": (
                state.get(
                    "draining_champion_open_positions",
                    0,
                )
            ),
            "challenger_open_positions": (
                state.get(
                    "draining_challenger_open_positions",
                    0,
                )
            ),
        },
        "test_champion_summary": (
            test_champion_summary
        ),
        "challenger_summary": (
            challenger_summary
        ),
    }

    _save_json(
        result_path,
        result,
    )

    state["status"] = TEST_STATUS_EVALUATION_READY
    state["final_result_path"] = str(
        result_path
    )
    state["final_result_created_at"] = (
        finalized_at
    )
    state["automatic_promotion_allowed"] = False

    _save_json(
        CHALLENGER_TEST_STATE_PATH,
        state,
    )

    return result

def record_challenger_observations(
    tokens: list[dict[str, Any]],
) -> dict[str, Any] | None:
    state = load_challenger_test_state()
    validate_champion_baseline_snapshot(
        state
    )


    if (
        state is None
        or state.get("status") != TEST_STATUS_TESTING
    ):
        return None

    test_id = str(state["test_id"])

    champion_threshold = int(
        state["champion_parameters"][
            "score_threshold"
        ]
    )

    minimum_observations = int(
        state.get(
            "minimum_observations",
            MIN_TEST_OBSERVATIONS,
        )
    )

    if state.get(
        "ready_for_evaluation",
        False,
    ):
        return {
            "added": 0,
            "admitted_addresses": [],
            "observations": int(
                state.get(
                    "observations",
                    0,
                )
            ),
            "champion_passes": int(
                state.get(
                    "champion_passes",
                    0,
                )
            ),
            "challenger_passes": int(
                state.get(
                    "challenger_passes",
                    0,
                )
            ),
            "agreements": int(
                state.get(
                    "agreements",
                    0,
                )
            ),
            "differences": int(
                state.get(
                    "differences",
                    0,
                )
            ),
            "ready_for_evaluation": True,
        }

    challenger_threshold = int(
        state["challenger_parameters"][
            "score_threshold"
        ]
    )

    history_path = (
        get_challenger_observation_path(
            test_id
        )
    )

    history = _load_json(
        history_path,
        [],
    )

    if not isinstance(history, list):
        history = []

    observed_addresses = {
        observation.get("token_address")
        for observation in history
        if isinstance(observation, dict)
    }

    added = 0
    admitted_addresses: list[str] = []

    for token in tokens:
        if len(history) >= minimum_observations:
            break

        token_address = token.get("address")

        if not token_address:
            continue

        if token_address in observed_addresses:
            continue

        try:
            score = int(
                float(token.get("score", 0))
            )
        except (TypeError, ValueError):
            continue

        champion_passed = (
            score >= champion_threshold
        )

        challenger_passed = (
            score >= challenger_threshold
        )

        observation = {
            "test_id": test_id,
            "observed_at": _now(),
            "token_address": token_address,
            "symbol": token.get(
                "symbol",
                "UNKNOWN",
            ),
            "score": score,
            "champion_threshold": (
                champion_threshold
            ),
            "challenger_threshold": (
                challenger_threshold
            ),
            "champion_passed": (
                champion_passed
            ),
            "challenger_passed": (
                challenger_passed
            ),
            "agreement": (
                champion_passed
                == challenger_passed
            ),
        }

        history.append(observation)

        admitted_addresses.append(
            str(token_address)
        )

        observed_addresses.add(
            token_address
        )

        added += 1

    observations = len(history)

    champion_passes = sum(
        bool(
            observation.get(
                "champion_passed"
            )
        )
        for observation in history
    )

    challenger_passes = sum(
        bool(
            observation.get(
                "challenger_passed"
            )
        )
        for observation in history
    )

    agreements = sum(
        bool(
            observation.get(
                "agreement"
            )
        )
        for observation in history
    )

    differences = (
        observations - agreements
    )

    state["observations"] = observations
    state["champion_passes"] = (
        champion_passes
    )
    state["challenger_passes"] = (
        challenger_passes
    )
    state["agreements"] = agreements
    state["differences"] = differences
    state["ready_for_evaluation"] = (
        observations
        >= minimum_observations
    )

    if (
        state["ready_for_evaluation"]
        and not state.get(
            "observation_collection_completed_at"
        )
    ):
        state[
            "observation_collection_completed_at"
        ] = _now()

    state["observation_sample_frozen"] = (
        state["ready_for_evaluation"]
    )

    if (
        state["ready_for_evaluation"]
        and state.get("status") == TEST_STATUS_TESTING
    ):
        state["status"] = TEST_STATUS_DRAINING
        state["draining_started_at"] = (
            state.get(
                "observation_collection_completed_at"
            )
            or _now()
        )

    # Testing still cannot promote itself.
    state[
        "automatic_promotion_allowed"
    ] = False

    state["last_observation_at"] = _now()
    state["last_observations_added"] = added

    _save_json(
        history_path,
        history,
    )

    _save_json(
        CHALLENGER_TEST_STATE_PATH,
        state,
    )

    return {
        "added": added,
        "admitted_addresses": admitted_addresses,
        "observations": observations,
        "champion_passes": (
            champion_passes
        ),
        "challenger_passes": (
            challenger_passes
        ),
        "agreements": agreements,
        "differences": differences,
        "ready_for_evaluation": state[
            "ready_for_evaluation"
        ],
    }

def update_challenger_drain_state(
    test_champion_summary: dict[str, Any],
    challenger_summary: dict[str, Any],
) -> dict[str, Any] | None:
    state = load_challenger_test_state()
    validate_champion_baseline_snapshot(
        state
    )


    if state is None:
        return None

    if state.get("status") != TEST_STATUS_DRAINING:
        return state

    champion_open_positions = len(
        test_champion_summary.get(
            "open_positions",
            [],
        )
    )

    challenger_open_positions = len(
        challenger_summary.get(
            "open_positions",
            [],
        )
    )

    state["draining_champion_open_positions"] = (
        champion_open_positions
    )

    state["draining_challenger_open_positions"] = (
        challenger_open_positions
    )

    drain_complete = (
        champion_open_positions == 0
        and challenger_open_positions == 0
    )

    state["drain_complete"] = drain_complete

    if (
        drain_complete
        and not state.get(
            "draining_completed_at"
        )
    ):
        state["draining_completed_at"] = _now()

    state["automatic_promotion_allowed"] = False

    _save_json(
        CHALLENGER_TEST_STATE_PATH,
        state,
    )

    return state

def get_active_proposal(
    champion_version: str,
) -> dict[str, Any] | None:
    history = _load_json(
        PROPOSAL_HISTORY_PATH,
        [],
    )

    if not isinstance(history, list):
        return None

    active = [
        proposal
        for proposal in history
        if isinstance(proposal, dict)
        and proposal.get("champion_version")
        == champion_version
        and proposal.get("status")
        in {
            PROPOSAL_STATUS_PROPOSED,
            PROPOSAL_STATUS_TESTING,
        }
    ]

    if not active:
        return None

    if len(active) > 1:
        raise RuntimeError(
            "More than one active proposal exists "
            f"for {champion_version}."
        )

    return active[0]


def validate_requested_champion_version(
    champion_version: str,
) -> None:
    canonical_champion = (
        load_champion_config()
    )

    # Preserve compatibility before the canonical
    # Phase 5 Champion store has been initialized.
    if canonical_champion is None:
        return

    if (
        canonical_champion.get(
            "champion_version"
        )
        != champion_version
    ):
        raise RuntimeError(
            "Cannot start Challenger test "
            "against a stale Champion."
        )


def validate_champion_baseline_snapshot(
    test_state: dict[str, Any] | None,
) -> None:
    if not isinstance(
        test_state,
        dict,
    ):
        return

    if (
        test_state.get("status")
        not in ACTIVE_TEST_STATUSES
    ):
        return

    canonical_champion = (
        load_champion_config()
    )

    # Preserve compatibility before the canonical
    # Phase 5 Champion store has been initialized.
    if canonical_champion is None:
        return

    if (
        test_state.get(
            "champion_version"
        )
        != canonical_champion.get(
            "champion_version"
        )
    ):
        raise RuntimeError(
            "Champion changed during an active "
            "Challenger test. The experiment "
            "baseline is stale and must be "
            "reconciled before continuing."
        )

def validate_execution_model_snapshot(
    test_state: dict[str, Any],
) -> None:

    if test_state.get("status") not in ACTIVE_TEST_STATUSES:
        return

    frozen_model = test_state.get("execution_model")

    if not isinstance(frozen_model, dict):
        raise RuntimeError(
            "Active Challenger test is missing its "
            "frozen execution model."
        )

    current_model = get_execution_model_config()

    if frozen_model != current_model:
        raise RuntimeError(
            "Execution model changed during an active "
            "Challenger test. The experiment is frozen "
            f"to {frozen_model.get('version', 'unknown')}; "
            f"current model is "
            f"{current_model.get('version', 'unknown')}."
        )
        
def recover_challenger_start_state(
    champion_version: str,
) -> dict[str, Any] | None:
    """Recover a partially persisted Challenger test start."""

    history = _load_json(
        PROPOSAL_HISTORY_PATH,
        [],
    )

    if not isinstance(history, list):
        raise ChallengerExperimentRecoveryError(
            "Proposal history is invalid during "
            "Challenger recovery."
        )

    queue = build_experiment_queue(
        history,
        champion_version,
    )

    active_proposal_id = queue[
        "active_proposal_id"
    ]

    state = load_challenger_test_state()

    if active_proposal_id is not None:
        matches = [
            proposal
            for proposal in history
            if isinstance(proposal, dict)
            and proposal.get("proposal_id")
            == active_proposal_id
            and proposal.get("status")
            == PROPOSAL_STATUS_TESTING
        ]

        if len(matches) != 1:
            raise ChallengerExperimentRecoveryError(
                "Active TESTING proposal could "
                "not be uniquely recovered."
            )

        proposal = matches[0]

        if state is None:
            raise ChallengerExperimentRecoveryError(
                "A TESTING proposal exists without "
                "its Challenger test state."
            )

        if (
            state.get("status")
            not in ACTIVE_TEST_STATUSES
        ):
            raise ChallengerExperimentRecoveryError(
                "A TESTING proposal does not have "
                "a matching active test state."
            )

        if (
            state.get("proposal_id")
            != proposal.get("proposal_id")
        ):
            raise ChallengerExperimentRecoveryError(
                "Active Challenger state belongs "
                "to a different proposal."
            )

        if (
            state.get("champion_version")
            != champion_version
        ):
            raise ChallengerExperimentRecoveryError(
                "Active Challenger state belongs "
                "to a different Champion version."
            )

        if (
            proposal.get("test_id")
            != state.get("test_id")
        ):
            raise ChallengerExperimentRecoveryError(
                "TESTING proposal and Challenger "
                "state have different test IDs."
            )

        validate_execution_model_snapshot(
            state
        )

        return state

    if state is None:
        return None

    if (
        state.get("status")
        not in ACTIVE_TEST_STATUSES
    ):
        return None

    if (
        state.get("champion_version")
        != champion_version
    ):
        raise ChallengerExperimentRecoveryError(
            "Unclaimed active Challenger state "
            "belongs to a different Champion version."
        )

    state_proposal_id = state.get(
        "proposal_id"
    )

    matches = [
        (
            index,
            proposal,
        )
        for index, proposal in enumerate(
            history
        )
        if isinstance(proposal, dict)
        and proposal.get("proposal_id")
        == state_proposal_id
        and proposal.get("champion_version")
        == champion_version
        and proposal.get("status")
        == PROPOSAL_STATUS_PROPOSED
    ]

    if len(matches) != 1:
        raise ChallengerExperimentRecoveryError(
            "Active Challenger state does not "
            "match exactly one queued proposal."
        )

    index, proposal = matches[0]

    state_test_id = state.get("test_id")

    if not state_test_id:
        raise ChallengerExperimentRecoveryError(
            "Active Challenger state is missing test_id."
        )

    validate_execution_model_snapshot(
        state
    )

    # State-first crash recovery owns the experiment
    # slot even when other proposals remain queued.
    proposal["status"] = (
        PROPOSAL_STATUS_TESTING
    )
    proposal["test_id"] = state_test_id
    proposal["testing_started_at"] = (
        state.get("started_at")
    )
    proposal[
        "automatic_promotion_allowed"
    ] = AUTOMATIC_PROMOTION_ALLOWED

    history[index] = proposal

    _save_json(
        PROPOSAL_HISTORY_PATH,
        history,
    )

    return state

def build_experiment_parameter_snapshots(
    current_parameters: dict[str, Any],
    proposed_parameters: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build complete, isolated Champion and Challenger configs."""

    from python.strategy_parameter_registry import (
        get_default_strategy_parameters,
        merge_strategy_parameters,
    )

    champion_parameters = (
        merge_strategy_parameters(
            get_default_strategy_parameters(),
            current_parameters,
        )
    )

    challenger_parameters = (
        merge_strategy_parameters(
            champion_parameters,
            proposed_parameters,
        )
    )

    return (
        dict(champion_parameters),
        dict(challenger_parameters),
    )


def start_challenger_test(
    champion_version: str,
) -> dict[str, Any] | None:
    validate_requested_champion_version(
        champion_version
    )

    recovered_state = (
        recover_challenger_start_state(
            champion_version
        )
    )

    if recovered_state is not None:
        return recovered_state

    history = _load_json(
        PROPOSAL_HISTORY_PATH,
        [],
    )

    if not isinstance(history, list):
        return None

    queue = build_experiment_queue(
        history,
        champion_version,
    )

    if (
        queue["active_proposal_id"]
        is not None
    ):
        raise ChallengerExperimentRecoveryError(
            "Active Challenger experiment was "
            "not recovered before queue selection."
        )

    next_proposal_id = queue[
        "next_proposal_id"
    ]

    if next_proposal_id is None:
        return None

    matches = [
        (
            index,
            proposal,
        )
        for index, proposal in enumerate(
            history
        )
        if isinstance(proposal, dict)
        and proposal.get("proposal_id")
        == next_proposal_id
        and proposal.get("champion_version")
        == champion_version
        and proposal.get("status")
        == PROPOSAL_STATUS_PROPOSED
    ]

    if len(matches) != 1:
        raise ChallengerExperimentRecoveryError(
            "Next queued proposal could not "
            "be uniquely selected."
        )

    index, proposal = matches[0]

    current_parameters = proposal.get(
        "current_parameters",
        {},
    )

    proposed_parameters = proposal.get(
        "proposed_parameters",
        {},
    )

    (
        champion_parameters,
        challenger_parameters,
    ) = build_experiment_parameter_snapshots(
        current_parameters,
        proposed_parameters,
    )

    test_id = (
        "challenger_test_"
        + datetime.now(
            timezone.utc
        ).strftime(
            "%Y%m%d_%H%M%S"
        )
    )

    test_state = {
        "test_id": test_id,
        "proposal_id": proposal["proposal_id"],
        "status": TEST_STATUS_TESTING,
        "started_at": _now(),
        "champion_version": champion_version,
        "challenger_version": proposal[
            "proposed_challenger_version"
        ],
        "champion_parameters": dict(
            champion_parameters
        ),
        "challenger_parameters": dict(
            challenger_parameters
        ),
        "execution_model": (
            get_execution_model_config()
        ),
        "minimum_observations": (
            MIN_TEST_OBSERVATIONS
        ),
        "observations": 0,
        "champion_passes": 0,
        "challenger_passes": 0,
        "agreements": 0,
        "differences": 0,
        "ready_for_evaluation": False,
        "automatic_promotion_allowed": (
            AUTOMATIC_PROMOTION_ALLOWED
        ),
    }

    # State first preserves Step 12 crash recovery.
    _save_json(
        CHALLENGER_TEST_STATE_PATH,
        test_state,
    )

    proposal["status"] = (
        PROPOSAL_STATUS_TESTING
    )
    proposal["test_id"] = test_id
    proposal["testing_started_at"] = (
        test_state["started_at"]
    )
    proposal[
        "automatic_promotion_allowed"
    ] = AUTOMATIC_PROMOTION_ALLOWED

    history[index] = proposal

    _save_json(
        PROPOSAL_HISTORY_PATH,
        history,
    )

    return test_state

def compare_final_test_performance(
    test_champion_summary: dict[str, Any],
    challenger_summary: dict[str, Any],
) -> dict[str, Any]:
    champion_performance_metrics = (
        calculate_experiment_metrics(
            test_champion_summary
        )
    )

    challenger_performance_metrics = (
        calculate_experiment_metrics(
            challenger_summary
        )
    )

    statistical_evidence = (
        calculate_experiment_evidence(
            test_champion_summary,
            challenger_summary,
        )
    )

    champion_pnl = _safe_float(
        test_champion_summary.get(
            "total_pnl",
            0.0,
        )
    )

    challenger_pnl = _safe_float(
        challenger_summary.get(
            "total_pnl",
            0.0,
        )
    )

    champion_win_rate = _safe_float(
        test_champion_summary.get(
            "win_rate",
            0.0,
        )
    )

    challenger_win_rate = _safe_float(
        challenger_summary.get(
            "win_rate",
            0.0,
        )
    )

    champion_pf_raw = (
        test_champion_summary.get(
            "profit_factor"
        )
    )

    challenger_pf_raw = (
        challenger_summary.get(
            "profit_factor"
        )
    )

    champion_pf = (
        None
        if champion_pf_raw is None
        else _safe_float(champion_pf_raw)
    )

    challenger_pf = (
        None
        if challenger_pf_raw is None
        else _safe_float(challenger_pf_raw)
    )

    pnl_better = (
        challenger_pnl > champion_pnl
    )

    win_rate_better = (
        challenger_win_rate
        > champion_win_rate
    )

    if champion_pf is None:
        profit_factor_better = (
            challenger_pf is not None
        )
    elif challenger_pf is None:
        profit_factor_better = False
    else:
        profit_factor_better = (
            challenger_pf > champion_pf
        )

    improvements = sum(
        [
            pnl_better,
            win_rate_better,
            profit_factor_better,
        ]
    )

    reasons: list[str] = []

    if pnl_better:
        reasons.append(
            "Challenger has better total P&L."
        )

    if win_rate_better:
        reasons.append(
            "Challenger has better win rate."
        )

    if profit_factor_better:
        reasons.append(
            "Challenger has better profit factor."
        )

    challenger_beats_champion = (
        improvements >= 2
    )

    if not challenger_beats_champion:
        reasons.append(
            "Challenger did not improve at "
            "least 2 of the 3 comparison metrics."
        )

    return {
        "comparison_rule": (
            "Challenger must improve at least "
            "2 of 3 metrics: total P&L, win rate, "
            "and profit factor."
        ),
        "improvements": improvements,
        "required_improvements": 2,
        "pnl_better": pnl_better,
        "win_rate_better": win_rate_better,
        "profit_factor_better": (
            profit_factor_better
        ),
        "challenger_beats_champion": (
            challenger_beats_champion
        ),
        "reasons": reasons,
        "statistical_evidence": (
            statistical_evidence
        ),
        "performance_metrics": {
            "champion": (
                champion_performance_metrics
            ),
            "challenger": (
                challenger_performance_metrics
            ),
        },
        "metrics": {
            "champion": {
                "total_pnl_usd": champion_pnl,
                "win_rate": champion_win_rate,
                "profit_factor": champion_pf,
            },
            "challenger": {
                "total_pnl_usd": challenger_pnl,
                "win_rate": challenger_win_rate,
                "profit_factor": challenger_pf,
            },
        },
    }

def _update_proposal_after_decision(
    proposal_id: str | None,
    decision: str,
    decided_at: str,
) -> bool:
    if not proposal_id:
        return False

    history = _load_json(
        PROPOSAL_HISTORY_PATH,
        [],
    )

    if not isinstance(history, list):
        return False

    target_status = (
        proposal_status_for_decision(
            decision
        )
    )

    changed = False

    for proposal in history:
        if not isinstance(proposal, dict):
            continue

        if (
            proposal.get("proposal_id")
            != proposal_id
        ):
            continue

        updates = {
            "decision": decision,
            "decision_at": decided_at,
            "automatic_promotion_allowed": (
                AUTOMATIC_PROMOTION_ALLOWED
            ),
            "status": target_status,
        }

        for key, value in updates.items():
            if proposal.get(key) != value:
                proposal[key] = value
                changed = True

        break

    if changed:
        _save_json(
            PROPOSAL_HISTORY_PATH,
            history,
        )

    return changed

def decide_challenger_test_if_ready(
) -> dict[str, Any] | None:
    state = load_challenger_test_state()
    validate_champion_baseline_snapshot(
        state
    )


    if state is None:
        return None

    if state.get("status") != TEST_STATUS_EVALUATION_READY:
        return None

    test_id = state.get("test_id")

    if not test_id:
        return None

    result_path = (
        get_challenger_test_result_path(
            str(test_id)
        )
    )

    result = _load_json(
        result_path,
        None,
    )

    if not isinstance(result, dict):
        return None

    existing_decision = result.get(
        "decision"
    )

    if existing_decision in {
        DECISION_ACCEPTED,
        DECISION_REJECTED,
    }:
        decided_at = (
            result.get("decided_at")
            or _now()
        )

        promotion_status = (
            result.get("promotion_status")
        )

        if not promotion_status:
            promotion_status = (
                promotion_status_for_decision(
                    existing_decision
                )
            )

        result["status"] = TEST_STATUS_DECIDED
        result["decided_at"] = decided_at
        result["promotion_status"] = (
            promotion_status
        )
        result[
            "automatic_promotion_allowed"
        ] = AUTOMATIC_PROMOTION_ALLOWED

        _save_json(
            result_path,
            result,
        )

        state["status"] = TEST_STATUS_DECIDED
        state["decision"] = existing_decision
        state["decided_at"] = decided_at
        state["promotion_status"] = (
            promotion_status
        )
        state[
            "automatic_promotion_allowed"
        ] = AUTOMATIC_PROMOTION_ALLOWED

        _save_json(
            CHALLENGER_TEST_STATE_PATH,
            state,
        )

        _update_proposal_after_decision(
            state.get("proposal_id"),
            existing_decision,
            decided_at,
        )

        record_decided_experiment(
            result
        )

        return result

    comparison = result.get("comparison")

    if not isinstance(comparison, dict):
        return None

    evidence_requirements = result.get(
        "evidence_requirements"
    )

    if not isinstance(
        evidence_requirements,
        dict,
    ):
        return None

    if evidence_requirements.get("ready") is not True:
        return None

    rejection_rules = (
        evaluate_experiment_rejection_rules(
            comparison=comparison,
            evidence_requirements=(
                evidence_requirements
            ),
        )
    )

    result["rejection_rules"] = rejection_rules

    final_decision = (
        evaluate_final_experiment_decision(
            comparison=comparison,
            evidence_requirements=(
                evidence_requirements
            ),
            rejection_rules=(
                rejection_rules
            ),
        )
    )

    result["decision_engine"] = (
        final_decision
    )

    if (
        final_decision.get(
            "decision_ready"
        )
        is not True
    ):
        return None

    decision = final_decision.get(
        "decision"
    )

    if decision not in {
        DECISION_ACCEPTED,
        DECISION_REJECTED,
    }:
        return None

    promotion_status = (
        promotion_status_for_decision(
            decision
        )
    )

    decided_at = _now()

    result["status"] = TEST_STATUS_DECIDED
    result["decision"] = decision
    result["decided_at"] = decided_at
    result["promotion_status"] = (
        promotion_status
    )
    result[
        "automatic_promotion_allowed"
    ] = AUTOMATIC_PROMOTION_ALLOWED

    _save_json(
        result_path,
        result,
    )

    state["status"] = TEST_STATUS_DECIDED
    state["decision"] = decision
    state["rejection_rules"] = (
        rejection_rules
    )
    state["decision_engine"] = (
        final_decision
    )
    state["decided_at"] = decided_at
    state["promotion_status"] = (
        promotion_status
    )
    state[
        "automatic_promotion_allowed"
    ] = AUTOMATIC_PROMOTION_ALLOWED

    _save_json(
        CHALLENGER_TEST_STATE_PATH,
        state,
    )

    _update_proposal_after_decision(
        state.get("proposal_id"),
        decision,
        decided_at,
    )

    record_decided_experiment(
        result
    )

    return result

def record_decided_experiment(
    result: dict[str, Any],
) -> bool:
    if result.get("status") != TEST_STATUS_DECIDED:
        return False

    test_id = result.get("test_id")

    if not test_id:
        return False

    history = _load_json(
        EXPERIMENT_HISTORY_PATH,
        [],
    )

    if not isinstance(history, list):
        history = []

    already_recorded = any(
        isinstance(item, dict)
        and item.get("test_id") == test_id
        for item in history
    )

    if already_recorded:
        return False

    history_record = dict(result)
    history_record[
        "history_recorded_at"
    ] = _now()

    history.append(history_record)

    _save_json(
        EXPERIMENT_HISTORY_PATH,
        history,
    )

    return True

def load_experiment_history(
) -> list[dict[str, Any]]:
    history = _load_json(
        EXPERIMENT_HISTORY_PATH,
        [],
    )

    if not isinstance(history, list):
        return []

    return [
        item
        for item in history
        if isinstance(item, dict)
    ]

def summarize_experiment_history(
) -> dict[str, Any]:
    history = load_experiment_history()

    accepted = [
        item
        for item in history
        if item.get("decision")
        == DECISION_ACCEPTED
    ]

    rejected = [
        item
        for item in history
        if item.get("decision")
        == DECISION_REJECTED
    ]

    decided_count = (
        len(accepted)
        + len(rejected)
    )

    acceptance_rate = (
        (
            len(accepted)
            / decided_count
        )
        * 100.0
        if decided_count
        else 0.0
    )

    latest = (
        history[-1]
        if history
        else {}
    )

    return {
        "total_experiments": len(history),
        "accepted": len(accepted),
        "rejected": len(rejected),
        "acceptance_rate": (
            acceptance_rate
        ),
        "latest_test_id": (
            latest.get("test_id")
        ),
        "latest_decision": (
            latest.get("decision")
        ),
        "latest_decided_at": (
            latest.get("decided_at")
        ),
    }

def recover_decided_experiment_history(
) -> bool:
    state = load_challenger_test_state()

    if state is None:
        return False

    if (
        state.get("status")
        != TEST_STATUS_DECIDED
    ):
        return False

    test_id = state.get("test_id")

    if not test_id:
        return False

    result_path = (
        get_challenger_test_result_path(
            str(test_id)
        )
    )

    result = _load_json(
        result_path,
        None,
    )

    if not isinstance(result, dict):
        return False

    if (
        result.get("status")
        != TEST_STATUS_DECIDED
    ):
        return False

    decision = result.get(
        "decision"
    )

    if decision not in {
        DECISION_ACCEPTED,
        DECISION_REJECTED,
    }:
        return False

    decided_at = (
        result.get("decided_at")
        or state.get("decided_at")
        or _now()
    )

    proposal_repaired = (
        _update_proposal_after_decision(
            state.get("proposal_id"),
            decision,
            decided_at,
        )
    )

    history_recorded = (
        record_decided_experiment(
            result
        )
    )

    return (
        proposal_repaired
        or history_recorded
    )
