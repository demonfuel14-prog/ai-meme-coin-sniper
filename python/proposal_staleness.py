"""Post-promotion stale proposal reconciliation.

This module updates proposal lifecycle metadata only.
It never mutates the canonical Champion, executes a
promotion, performs rollback, or enables real-money
execution.
"""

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
    build_parameter_fingerprint,
    validate_champion_config,
)
from python.experiment_contract import (
    PROPOSAL_STATUS_ACCEPTED_PENDING_PROMOTION,
    PROPOSAL_STATUS_PROPOSED,
    PROPOSAL_STATUS_TESTING,
)
from python.strategy_parameter_registry import (
    StrategyParameterValidationError,
    get_default_strategy_parameters,
    merge_strategy_parameters,
)
from python.strategy_proposals import (
    PROPOSAL_HISTORY_PATH,
)


PROPOSAL_STALENESS_VERSION = (
    "proposal_staleness_v1"
)

PROPOSAL_STATUS_STALE_CHAMPION = (
    "STALE_CHAMPION"
)

PROPOSAL_STATUS_PROMOTED = "PROMOTED"

STALE_PROPOSAL_ELIGIBLE_STATUSES = frozenset(
    {
        PROPOSAL_STATUS_PROPOSED,
        PROPOSAL_STATUS_ACCEPTED_PENDING_PROMOTION,
    }
)


class ProposalStalenessError(RuntimeError):
    """Raised when proposal reconciliation cannot be proven safe."""


def _now() -> str:
    return datetime.now(
        timezone.utc
    ).isoformat()


def _require_mapping(
    value: Any,
    label: str,
) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ProposalStalenessError(
            f"{label} must be a dictionary."
        )

    return value


def _complete_parameters(
    parameters: Any,
) -> dict[str, Any]:
    if not isinstance(parameters, dict):
        raise ProposalStalenessError(
            "Proposal current_parameters "
            "must be a dictionary."
        )

    try:
        return merge_strategy_parameters(
            get_default_strategy_parameters(),
            parameters,
        )

    except (
        StrategyParameterValidationError,
        TypeError,
        ValueError,
    ) as exc:
        raise ProposalStalenessError(
            "Proposal baseline parameters "
            "are invalid."
        ) from exc


def _candidate_parameters(
    proposal: dict[str, Any],
) -> dict[str, Any]:
    baseline = _complete_parameters(
        proposal.get(
            "current_parameters"
        )
    )

    proposed = proposal.get(
        "proposed_parameters"
    )

    if not isinstance(proposed, dict):
        raise ProposalStalenessError(
            "Proposal proposed_parameters "
            "must be a dictionary."
        )

    try:
        return merge_strategy_parameters(
            baseline,
            proposed,
        )

    except (
        StrategyParameterValidationError,
        TypeError,
        ValueError,
    ) as exc:
        raise ProposalStalenessError(
            "Proposal candidate parameters "
            "are invalid."
        ) from exc


def _proposal_matches_champion(
    proposal: dict[str, Any],
    champion: dict[str, Any],
) -> bool:
    if (
        proposal.get(
            "champion_version"
        )
        != champion[
            "champion_version"
        ]
    ):
        return False

    baseline = _complete_parameters(
        proposal.get(
            "current_parameters"
        )
    )

    try:
        fingerprint = (
            build_parameter_fingerprint(
                baseline
            )
        )

    except ChampionConfigStoreError as exc:
        raise ProposalStalenessError(
            "Proposal baseline fingerprint "
            "is invalid."
        ) from exc

    return (
        fingerprint
        == champion[
            "parameters_fingerprint"
        ]
    )


def _validate_promoted_proposal(
    proposal: dict[str, Any],
    champion: dict[str, Any],
) -> None:
    if (
        proposal.get(
            "proposed_challenger_version"
        )
        != champion[
            "champion_version"
        ]
    ):
        raise ProposalStalenessError(
            "Promoted proposal target version "
            "does not match the canonical Champion."
        )

    candidate = _candidate_parameters(
        proposal
    )

    try:
        candidate_fingerprint = (
            build_parameter_fingerprint(
                candidate
            )
        )

    except ChampionConfigStoreError as exc:
        raise ProposalStalenessError(
            "Promoted proposal candidate "
            "fingerprint is invalid."
        ) from exc

    if (
        candidate_fingerprint
        != champion[
            "parameters_fingerprint"
        ]
    ):
        raise ProposalStalenessError(
            "Promoted proposal target parameters "
            "do not match the canonical Champion."
        )


def _load_history(
    path: Path,
) -> list[dict[str, Any]]:
    history_path = Path(path)

    if not history_path.exists():
        return []

    try:
        raw = json.loads(
            history_path.read_text(
                encoding="utf-8-sig"
            )
        )

    except (
        OSError,
        UnicodeError,
        json.JSONDecodeError,
    ) as exc:
        raise ProposalStalenessError(
            "Proposal history could not "
            "be loaded."
        ) from exc

    if not isinstance(raw, list):
        raise ProposalStalenessError(
            "Proposal history must be "
            "a JSON list."
        )

    history = []

    for index, item in enumerate(raw):
        if not isinstance(item, dict):
            raise ProposalStalenessError(
                "Proposal history entry "
                f"{index} must be a dictionary."
            )

        history.append(
            deepcopy(item)
        )

    return history


def _atomic_write_history(
    history: list[dict[str, Any]],
    path: Path,
) -> None:
    history_path = Path(path)

    history_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=history_path.parent,
            prefix=(
                f".{history_path.name}."
            ),
            suffix=".tmp",
            delete=False,
        ) as handle:
            temp_path = Path(
                handle.name
            )

            json.dump(
                history,
                handle,
                indent=2,
                sort_keys=True,
                allow_nan=False,
            )

            handle.write("\n")
            handle.flush()
            os.fsync(
                handle.fileno()
            )

        staged = _load_history(
            temp_path
        )

        if staged != history:
            raise ProposalStalenessError(
                "Staged proposal history "
                "verification failed."
            )

        os.replace(
            temp_path,
            history_path,
        )

        temp_path = None

    except ProposalStalenessError:
        raise

    except (
        OSError,
        TypeError,
        ValueError,
    ) as exc:
        raise ProposalStalenessError(
            "Proposal history atomic "
            "persistence failed."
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


def reconcile_stale_proposals_after_promotion(
    *,
    current_champion: dict[str, Any],
    promoted_proposal_id: str,
    path: Path = PROPOSAL_HISTORY_PATH,
) -> dict[str, Any]:
    """Reconcile proposal state after a completed promotion."""

    champion = _require_mapping(
        current_champion,
        "current_champion",
    )

    if (
        not isinstance(
            promoted_proposal_id,
            str,
        )
        or not promoted_proposal_id.strip()
    ):
        raise ProposalStalenessError(
            "promoted_proposal_id must be "
            "a non-empty string."
        )

    try:
        validate_champion_config(
            champion
        )

    except ChampionConfigStoreError as exc:
        raise ProposalStalenessError(
            "Canonical Champion is invalid."
        ) from exc

    history = _load_history(
        Path(path)
    )

    if not history:
        return {
            "proposal_staleness_version": (
                PROPOSAL_STALENESS_VERSION
            ),
            "current_champion_version": (
                champion[
                    "champion_version"
                ]
            ),
            "promoted_proposal_id": (
                promoted_proposal_id
            ),
            "history_present": False,
            "history_changed": False,
            "promoted_proposals": 0,
            "stale_proposals": 0,
            "testing_proposals_deferred": 0,
            "champion_mutation_performed": False,
            "transaction_executed": False,
            "automatic_champion_promotion_allowed": False,
            "unattended_promotion_allowed": False,
            "real_money_execution_allowed": False,
            "automatic_rollback_allowed": False,
        }

    updated = deepcopy(
        history
    )

    changed = False
    promoted_count = 0
    stale_count = 0
    testing_deferred = 0
    promoted_seen = 0

    for proposal in updated:
        proposal_id = proposal.get(
            "proposal_id"
        )

        status = proposal.get(
            "status"
        )

        # The proposal that actually produced the
        # new Champion is terminal PROMOTED, not stale.
        if (
            proposal_id
            == promoted_proposal_id
        ):
            promoted_seen += 1

            if promoted_seen > 1:
                raise ProposalStalenessError(
                    "Promoted proposal ID appears "
                    "more than once."
                )

            if (
                status
                == PROPOSAL_STATUS_PROMOTED
            ):
                _validate_promoted_proposal(
                    proposal,
                    champion,
                )

                if (
                    proposal.get(
                        "promoted_to_champion_version"
                    )
                    != champion[
                        "champion_version"
                    ]
                ):
                    raise ProposalStalenessError(
                        "Persisted promoted proposal "
                        "metadata conflicts with "
                        "the canonical Champion."
                    )

                promoted_count += 1
                continue

            if (
                status
                != PROPOSAL_STATUS_ACCEPTED_PENDING_PROMOTION
            ):
                raise ProposalStalenessError(
                    "Promoted proposal is not in "
                    "accepted-pending-promotion state."
                )

            _validate_promoted_proposal(
                proposal,
                champion,
            )

            proposal["status"] = (
                PROPOSAL_STATUS_PROMOTED
            )

            proposal[
                "promoted_to_champion_version"
            ] = champion[
                "champion_version"
            ]

            proposal[
                "promoted_at"
            ] = _now()

            promoted_count += 1
            changed = True

            continue

        # TESTING belongs to Step 12. Detect it,
        # but do not silently rewrite an experiment.
        if (
            status
            == PROPOSAL_STATUS_TESTING
        ):
            if not _proposal_matches_champion(
                proposal,
                champion,
            ):
                testing_deferred += 1

            continue

        if (
            status
            not in STALE_PROPOSAL_ELIGIBLE_STATUSES
        ):
            continue

        if _proposal_matches_champion(
            proposal,
            champion,
        ):
            continue

        proposal["status"] = (
            PROPOSAL_STATUS_STALE_CHAMPION
        )

        proposal[
            "stale_reason"
        ] = "champion_promoted"

        proposal[
            "superseded_by_champion_version"
        ] = champion[
            "champion_version"
        ]

        proposal[
            "stale_at"
        ] = _now()

        stale_count += 1
        changed = True

    if changed:
        _atomic_write_history(
            updated,
            Path(path),
        )

        persisted = _load_history(
            Path(path)
        )

        if persisted != updated:
            raise ProposalStalenessError(
                "Persisted stale proposal "
                "reconciliation verification failed."
            )

    return {
        "proposal_staleness_version": (
            PROPOSAL_STALENESS_VERSION
        ),
        "current_champion_version": (
            champion[
                "champion_version"
            ]
        ),
        "promoted_proposal_id": (
            promoted_proposal_id
        ),
        "history_present": True,
        "history_changed": changed,
        "promoted_proposals": (
            promoted_count
        ),
        "stale_proposals": (
            stale_count
        ),
        "testing_proposals_deferred": (
            testing_deferred
        ),
        "champion_mutation_performed": False,
        "transaction_executed": False,
        "automatic_champion_promotion_allowed": False,
        "unattended_promotion_allowed": False,
        "real_money_execution_allowed": False,
        "automatic_rollback_allowed": False,
    }
