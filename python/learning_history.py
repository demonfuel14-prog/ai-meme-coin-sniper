from __future__ import annotations

import hashlib
import json
import os
import tempfile
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from python.storage_paths import data_path


from python.proposal_evidence import (
    assess_proposal_evidence,
    proposal_selection_provenance_is_valid,
)

LEARNING_HISTORY_VERSION = "learning_history_v1"

LEARNING_HISTORY_PATH = data_path(
    "learning_history.json"
)


class LearningHistoryPersistenceError(
    RuntimeError
):
    """Learning history cannot be safely loaded or saved."""


def build_learning_history_id(
    champion_version: str,
    selection_dataset_fingerprint: str,
    current_parameters: dict[str, Any],
) -> str:
    """Build deterministic identity for one learning evaluation."""

    if (
        not isinstance(
            champion_version,
            str,
        )
        or not champion_version.strip()
    ):
        raise LearningHistoryPersistenceError(
            "Learning history identity requires a "
            "non-empty Champion version."
        )

    if (
        not isinstance(
            selection_dataset_fingerprint,
            str,
        )
        or len(
            selection_dataset_fingerprint
        )
        != 64
        or any(
            character
            not in "0123456789abcdef"
            for character
            in selection_dataset_fingerprint
        )
    ):
        raise LearningHistoryPersistenceError(
            "Learning history identity requires a "
            "lowercase SHA-256 dataset fingerprint."
        )

    if not isinstance(
        current_parameters,
        dict,
    ):
        raise LearningHistoryPersistenceError(
            "Learning history identity requires "
            "strategy parameters as a dictionary."
        )

    identity_payload = {
        "version": LEARNING_HISTORY_VERSION,
        "champion_version": (
            champion_version
        ),
        "selection_dataset_fingerprint": (
            selection_dataset_fingerprint
        ),
        "current_parameters": (
            deepcopy(
                current_parameters
            )
        ),
    }

    try:
        canonical_payload = json.dumps(
            identity_payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode(
            "utf-8"
        )

    except (
        TypeError,
        ValueError,
    ) as error:
        raise LearningHistoryPersistenceError(
            "Learning history identity inputs "
            "must be JSON serializable."
        ) from error

    digest = hashlib.sha256(
        canonical_payload
    ).hexdigest()

    return (
        "learning_"
        + digest
    )


def learning_history_contains(
    history_id: str,
    path: Path = LEARNING_HISTORY_PATH,
) -> bool:
    """Return whether a learning evaluation survived in history."""

    if (
        not isinstance(
            history_id,
            str,
        )
        or not history_id.strip()
    ):
        raise LearningHistoryPersistenceError(
            "Learning history lookup requires a "
            "non-empty history_id."
        )

    history = load_learning_history(
        path
    )

    return any(
        record.get(
            "history_id"
        )
        == history_id
        for record in history
    )


_PROPOSAL_EVIDENCE_SUMMARY_FIELDS = frozenset(
    {
        "version",
        "ready",
        "champion_version",
        "development_rows",
        "champion_rows",
        "usable_outcome_rows",
        "wins",
        "losses",
        "breakevens",
        "invalid_outcome_rows",
        "minimum_champion_development_rows",
        "minimum_usable_outcome_rows",
        "minimum_win_rows",
        "minimum_loss_rows",
        "selection_dataset_fingerprint",
        "blocking_reasons",
    }
)


def _validate_proposal_evidence_summary(
    proposal_evidence: Any,
    champion_version: str,
    selection_dataset_fingerprint: str | None = None,
) -> str:
    if not isinstance(
        proposal_evidence,
        dict,
    ):
        raise LearningHistoryPersistenceError(
            "Proposal evidence must be a dictionary."
        )

    unknown_fields = (
        set(
            proposal_evidence
        )
        - _PROPOSAL_EVIDENCE_SUMMARY_FIELDS
    )

    if unknown_fields:
        raise LearningHistoryPersistenceError(
            "Proposal evidence contains fields that "
            "must not be persisted in learning history: "
            + ", ".join(
                sorted(
                    str(field)
                    for field in unknown_fields
                )
            )
        )

    evidence_version = proposal_evidence.get(
        "version"
    )

    if evidence_version != "proposal_evidence_v1":
        raise LearningHistoryPersistenceError(
            "Unsupported proposal evidence version."
        )

    evidence_champion = proposal_evidence.get(
        "champion_version"
    )

    if (
        evidence_champion
        != champion_version
    ):
        raise LearningHistoryPersistenceError(
            "Proposal evidence Champion does not "
            "match the learning evaluation Champion."
        )

    evidence_fingerprint = proposal_evidence.get(
        "selection_dataset_fingerprint"
    )

    if (
        not isinstance(
            evidence_fingerprint,
            str,
        )
        or len(
            evidence_fingerprint
        )
        != 64
        or any(
            character
            not in "0123456789abcdef"
            for character
            in evidence_fingerprint
        )
    ):
        raise LearningHistoryPersistenceError(
            "Proposal evidence requires a valid "
            "lowercase SHA-256 dataset fingerprint."
        )

    if (
        selection_dataset_fingerprint
        is not None
        and selection_dataset_fingerprint
        != evidence_fingerprint
    ):
        raise LearningHistoryPersistenceError(
            "Proposal evidence fingerprint does not "
            "match the protected selection dataset."
        )

    ready = proposal_evidence.get(
        "ready"
    )

    if not isinstance(
        ready,
        bool,
    ):
        raise LearningHistoryPersistenceError(
            "Proposal evidence ready flag must "
            "be boolean."
        )

    blocking_reasons = proposal_evidence.get(
        "blocking_reasons"
    )

    if not isinstance(
        blocking_reasons,
        list,
    ):
        raise LearningHistoryPersistenceError(
            "Proposal evidence blocking reasons "
            "must be a list."
        )

    try:
        json.dumps(
            proposal_evidence,
            allow_nan=False,
        )
    except (
        TypeError,
        ValueError,
    ) as error:
        raise LearningHistoryPersistenceError(
            "Proposal evidence summary must be "
            "JSON serializable."
        ) from error

    return evidence_fingerprint


def build_learning_history_record(
    champion_version: str,
    current_parameters: dict[str, Any],
    proposal_evidence: dict[str, Any],
    proposal: dict[str, Any] | None = None,
    selection_dataset_fingerprint: str | None = None,
) -> dict[str, Any]:
    """Build one durable, restart-safe learning event."""

    if (
        not isinstance(
            champion_version,
            str,
        )
        or not champion_version.strip()
    ):
        raise LearningHistoryPersistenceError(
            "Learning history record requires a "
            "non-empty Champion version."
        )

    if not isinstance(
        current_parameters,
        dict,
    ):
        raise LearningHistoryPersistenceError(
            "Learning history record requires "
            "strategy parameters as a dictionary."
        )

    evidence_fingerprint = (
        _validate_proposal_evidence_summary(
            proposal_evidence=proposal_evidence,
            champion_version=champion_version,
            selection_dataset_fingerprint=(
                selection_dataset_fingerprint
            ),
        )
    )

    history_id = build_learning_history_id(
        champion_version=champion_version,
        selection_dataset_fingerprint=(
            evidence_fingerprint
        ),
        current_parameters=current_parameters,
    )

    result = "NO_PROPOSAL"
    proposal_id = None

    if proposal is not None:
        if not isinstance(
            proposal,
            dict,
        ):
            raise LearningHistoryPersistenceError(
                "Created proposal must be a dictionary."
            )

        if proposal_evidence.get(
            "ready"
        ) is not True:
            raise LearningHistoryPersistenceError(
                "A proposal cannot be recorded from "
                "insufficient evidence."
            )

        proposal_id = proposal.get(
            "proposal_id"
        )

        if (
            not isinstance(
                proposal_id,
                str,
            )
            or not proposal_id.strip()
        ):
            raise LearningHistoryPersistenceError(
                "Created proposal requires a "
                "non-empty proposal_id."
            )

        if (
            proposal.get(
                "champion_version"
            )
            != champion_version
        ):
            raise LearningHistoryPersistenceError(
                "Created proposal Champion does not "
                "match the learning evaluation."
            )

        if (
            proposal.get(
                "current_parameters"
            )
            != current_parameters
        ):
            raise LearningHistoryPersistenceError(
                "Created proposal parameters do not "
                "match the learning evaluation."
            )

        if (
            proposal.get(
                "proposal_evidence"
            )
            != proposal_evidence
        ):
            raise LearningHistoryPersistenceError(
                "Created proposal evidence does not "
                "match the learning evaluation."
            )

        result = "PROPOSAL_CREATED"

    record = {
        "version": LEARNING_HISTORY_VERSION,
        "history_id": history_id,
        "recorded_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "champion_version": (
            champion_version
        ),
        "current_parameters": deepcopy(
            current_parameters
        ),
        "selection_dataset_fingerprint": (
            evidence_fingerprint
        ),
        "proposal_evidence": deepcopy(
            proposal_evidence
        ),
        "result": result,
        "proposal_id": proposal_id,
    }

    _validate_record(
        record
    )

    return record


def _validate_record(
    record: Any,
) -> None:
    if not isinstance(record, dict):
        raise LearningHistoryPersistenceError(
            "Learning history record must be a dictionary."
        )

    history_id = record.get(
        "history_id"
    )

    if (
        not isinstance(history_id, str)
        or not history_id.strip()
    ):
        raise LearningHistoryPersistenceError(
            "Learning history record requires a "
            "non-empty history_id."
        )

    try:
        json.dumps(
            record,
            allow_nan=False,
        )
    except (TypeError, ValueError) as error:
        raise LearningHistoryPersistenceError(
            "Learning history record must be "
            "JSON serializable."
        ) from error


def _validate_history(
    history: Any,
) -> list[dict[str, Any]]:
    if not isinstance(history, list):
        raise LearningHistoryPersistenceError(
            "Learning history must be a list."
        )

    seen_history_ids: set[str] = set()

    for index, record in enumerate(
        history
    ):
        try:
            _validate_record(record)
        except LearningHistoryPersistenceError as error:
            raise LearningHistoryPersistenceError(
                "Invalid learning history record "
                f"at index {index}."
            ) from error

        history_id = record[
            "history_id"
        ]

        if history_id in seen_history_ids:
            raise LearningHistoryPersistenceError(
                "Learning history contains duplicate "
                f"history_id {history_id!r}."
            )

        seen_history_ids.add(
            history_id
        )

    return history


def load_learning_history(
    path: Path = LEARNING_HISTORY_PATH,
) -> list[dict[str, Any]]:
    history_path = Path(path)

    if not history_path.exists():
        return []

    try:
        with history_path.open(
            "r",
            encoding="utf-8",
        ) as history_file:
            history = json.load(
                history_file
            )

    except (
        OSError,
        UnicodeError,
        json.JSONDecodeError,
    ) as error:
        raise LearningHistoryPersistenceError(
            "Learning history could not be "
            "loaded safely."
        ) from error

    _validate_history(
        history
    )

    return deepcopy(
        history
    )


def _atomic_save_history(
    path: Path,
    history: list[dict[str, Any]],
) -> None:
    history_path = Path(path)

    _validate_history(
        history
    )

    history_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_path: Path | None = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=history_path.parent,
            prefix=f".{history_path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary_file:
            temporary_path = Path(
                temporary_file.name
            )

            json.dump(
                history,
                temporary_file,
                indent=2,
                allow_nan=False,
            )

            temporary_file.write(
                "\n"
            )

            temporary_file.flush()

            os.fsync(
                temporary_file.fileno()
            )

        os.replace(
            temporary_path,
            history_path,
        )

    except (
        OSError,
        TypeError,
        ValueError,
    ) as error:
        if (
            temporary_path is not None
            and temporary_path.exists()
        ):
            try:
                temporary_path.unlink()
            except OSError:
                pass

        raise LearningHistoryPersistenceError(
            "Learning history could not be "
            "saved safely."
        ) from error


def record_learning_history(
    record: dict[str, Any],
    path: Path = LEARNING_HISTORY_PATH,
) -> bool:
    _validate_record(
        record
    )

    history_path = Path(path)

    history = load_learning_history(
        history_path
    )

    history_id = record[
        "history_id"
    ]

    already_recorded = any(
        existing.get(
            "history_id"
        )
        == history_id
        for existing in history
    )

    if already_recorded:
        return False

    updated_history = deepcopy(
        history
    )

    updated_history.append(
        deepcopy(record)
    )

    _atomic_save_history(
        history_path,
        updated_history,
    )

    return True

def _learning_history_records_match(
    existing: dict[str, Any],
    expected: dict[str, Any],
) -> bool:
    """Compare durable event identity while ignoring timestamp value."""

    if not isinstance(
        existing,
        dict,
    ):
        return False

    if set(existing) != set(expected):
        return False

    recorded_at = existing.get(
        "recorded_at"
    )

    if (
        not isinstance(
            recorded_at,
            str,
        )
        or not recorded_at.strip()
    ):
        return False

    for key, expected_value in expected.items():
        if key == "recorded_at":
            continue

        if existing.get(key) != expected_value:
            return False

    return True


def recover_learning_history_from_proposal_history(
    proposal_history_path: Path | None = None,
    learning_history_path: Path = LEARNING_HISTORY_PATH,
) -> dict[str, int]:
    """Recover missing proposal-created learning events after restart.

    Proposal history is treated as the durable source for proposals
    that already contain Step 13 proposal evidence. Legacy proposals
    without that evidence are intentionally left unchanged and skipped.
    """

    from python import strategy_proposals

    if proposal_history_path is None:
        proposal_history_path = (
            strategy_proposals
            .PROPOSAL_HISTORY_PATH
        )

    proposal_history = (
        strategy_proposals._load_json(
            proposal_history_path,
            [],
        )
    )

    if not isinstance(
        proposal_history,
        list,
    ):
        raise (
            strategy_proposals
            .StrategyProposalPersistenceError(
                "Proposal history must be a JSON list."
            )
        )

    summary = {
        "proposal_records": len(
            proposal_history
        ),
        "eligible_records": 0,
        "recovered": 0,
        "already_present": 0,
        "skipped_legacy": 0,
    }

    eligible_proposals = []

    for index, proposal in enumerate(
        proposal_history
    ):
        if not isinstance(
            proposal,
            dict,
        ):
            raise (
                strategy_proposals
                .StrategyProposalPersistenceError(
                    "Proposal history record "
                    f"{index} must be a dictionary."
                )
            )

        if "proposal_evidence" not in proposal:
            summary[
                "skipped_legacy"
            ] += 1
            continue

        summary[
            "eligible_records"
        ] += 1

        eligible_proposals.append(
            proposal
        )

    if not eligible_proposals:
        return summary

    existing_history = (
        load_learning_history(
            learning_history_path
        )
    )

    existing_by_id = {
        record["history_id"]: record
        for record in existing_history
    }

    missing_records = []

    # Preflight every recoverable proposal before any write.
    # A conflict therefore cannot cause a partial recovery batch.
    for proposal in eligible_proposals:
        expected_record = (
            build_learning_history_record(
                champion_version=proposal.get(
                    "champion_version"
                ),
                current_parameters=proposal.get(
                    "current_parameters"
                ),
                proposal_evidence=proposal.get(
                    "proposal_evidence"
                ),
                proposal=proposal,
            )
        )

        history_id = expected_record[
            "history_id"
        ]

        existing = existing_by_id.get(
            history_id
        )

        if existing is None:
            missing_records.append(
                expected_record
            )
            continue

        if not _learning_history_records_match(
            existing,
            expected_record,
        ):
            raise LearningHistoryPersistenceError(
                "Existing learning history conflicts "
                "with persisted proposal recovery."
            )

        summary[
            "already_present"
        ] += 1

    for record in missing_records:
        recorded = record_learning_history(
            record,
            learning_history_path,
        )

        if not recorded:
            # This can occur only if another writer inserted
            # the deterministic event after our preflight.
            refreshed = load_learning_history(
                learning_history_path
            )

            matching = next(
                (
                    item
                    for item in refreshed
                    if item.get(
                        "history_id"
                    )
                    == record[
                        "history_id"
                    ]
                ),
                None,
            )

            if (
                matching is None
                or not _learning_history_records_match(
                    matching,
                    record,
                )
            ):
                raise LearningHistoryPersistenceError(
                    "Learning history changed during "
                    "proposal recovery."
                )

            summary[
                "already_present"
            ] += 1
            continue

        summary[
            "recovered"
        ] += 1

    return summary

def _evaluate_and_record_learning_without_experiment_database_context(
    champion_version: str,
    current_parameters: dict[str, Any],
    paper_summary: dict[str, Any],
    selection_dataset: dict[str, Any],
    learning_history_path: Path = LEARNING_HISTORY_PATH,
    candidate: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run one restart-safe Learning Engine evaluation.

    Recovery happens before any new evaluation. Active proposals block
    a fresh evaluation. Only protected Step 13 selection data may be
    assessed. Every completed evaluation receives one deterministic
    Learning History identity.
    """

    from python import strategy_proposals

    recovery = (
        recover_learning_history_from_proposal_history(
            proposal_history_path=(
                strategy_proposals
                .PROPOSAL_HISTORY_PATH
            ),
            learning_history_path=(
                learning_history_path
            ),
        )
    )

    if strategy_proposals.active_proposal_exists(
        champion_version
    ):
        return {
            "status": "SKIPPED_ACTIVE_PROPOSAL",
            "history_recorded": False,
            "history_id": None,
            "proposal": None,
            "proposal_evidence": None,
            "recovery": recovery,
        }

    if (
        selection_dataset is None
        or not proposal_selection_provenance_is_valid(
            selection_dataset
        )
    ):
        return {
            "status": "SKIPPED_INVALID_SELECTION",
            "history_recorded": False,
            "history_id": None,
            "proposal": None,
            "proposal_evidence": None,
            "recovery": recovery,
        }

    proposal_evidence = (
        assess_proposal_evidence(
            selection_dataset,
            champion_version=champion_version,
        )
    )

    selection_dataset_fingerprint = (
        proposal_evidence.get(
            "selection_dataset_fingerprint"
        )
    )

    history_id = build_learning_history_id(
        champion_version=champion_version,
        selection_dataset_fingerprint=(
            selection_dataset_fingerprint
        ),
        current_parameters=current_parameters,
    )

    if learning_history_contains(
        history_id,
        learning_history_path,
    ):
        return {
            "status": "ALREADY_RECORDED",
            "history_recorded": False,
            "history_id": history_id,
            "proposal": None,
            "proposal_evidence": deepcopy(
                proposal_evidence
            ),
            "recovery": recovery,
        }

    proposal = None

    if proposal_evidence.get(
        "ready"
    ) is True:
        proposal = (
            strategy_proposals.propose_strategy(
                champion_version=champion_version,
                current_parameters=(
                    current_parameters
                ),
                paper_summary=paper_summary,
                candidate=candidate,
                selection_dataset=(
                    selection_dataset
                ),
            )
        )

        # Another writer or process may have created an active
        # proposal after our initial check. Do not consume the
        # deterministic evaluation ID as NO_PROPOSAL in that case.
        if (
            proposal is None
            and strategy_proposals.active_proposal_exists(
                champion_version
            )
        ):
            recovery = (
                recover_learning_history_from_proposal_history(
                    proposal_history_path=(
                        strategy_proposals
                        .PROPOSAL_HISTORY_PATH
                    ),
                    learning_history_path=(
                        learning_history_path
                    ),
                )
            )

            return {
                "status": "SKIPPED_ACTIVE_PROPOSAL",
                "history_recorded": False,
                "history_id": None,
                "proposal": None,
                "proposal_evidence": deepcopy(
                    proposal_evidence
                ),
                "recovery": recovery,
            }

    record = build_learning_history_record(
        champion_version=champion_version,
        current_parameters=current_parameters,
        proposal_evidence=proposal_evidence,
        proposal=proposal,
        selection_dataset_fingerprint=(
            selection_dataset_fingerprint
        ),
    )

    recorded = record_learning_history(
        record,
        learning_history_path,
    )

    if not recorded:
        existing_history = (
            load_learning_history(
                learning_history_path
            )
        )

        existing = next(
            (
                item
                for item in existing_history
                if item.get(
                    "history_id"
                )
                == record[
                    "history_id"
                ]
            ),
            None,
        )

        if (
            existing is None
            or not _learning_history_records_match(
                existing,
                record,
            )
        ):
            raise LearningHistoryPersistenceError(
                "Learning history changed during "
                "evaluation persistence."
            )

        return {
            "status": "ALREADY_RECORDED",
            "history_recorded": False,
            "history_id": record[
                "history_id"
            ],
            "proposal": deepcopy(
                proposal
            ),
            "proposal_evidence": deepcopy(
                proposal_evidence
            ),
            "recovery": recovery,
        }

    status = (
        "PROPOSAL_CREATED"
        if proposal is not None
        else "NO_PROPOSAL"
    )

    return {
        "status": status,
        "history_recorded": True,
        "history_id": record[
            "history_id"
        ],
        "proposal": deepcopy(
            proposal
        ),
        "proposal_evidence": deepcopy(
            proposal_evidence
        ),
        "recovery": recovery,
    }


def evaluate_and_record_learning(
    champion_version: str,
    current_parameters: dict[str, Any],
    paper_summary: dict[str, Any],
    selection_dataset: dict[str, Any],
    learning_history_path: Path = LEARNING_HISTORY_PATH,
    candidate: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run Learning Engine evaluation with read-only experiment memory.

    The existing persistence/recovery evaluator remains authoritative.
    Experiment Database memory is attached only as informational context
    after the protected evaluation completes. Historical memory cannot
    accept/reject proposals, mutate Champion, promote, roll back, or trade.
    """
    from python.experiment_database import (
        EXPERIMENT_DATABASE_PATH,
    )
    from python.execution_simulator import (
        get_execution_model_config,
    )
    from python.learning_experiment_database_context import (
        build_learning_experiment_database_context,
    )

    result = (
        _evaluate_and_record_learning_without_experiment_database_context(
            champion_version=champion_version,
            current_parameters=current_parameters,
            paper_summary=paper_summary,
            selection_dataset=selection_dataset,
            learning_history_path=learning_history_path,
            candidate=candidate,
        )
    )

    proposal = result.get(
        "proposal"
    )

    proposed_parameters = None

    if isinstance(
        proposal,
        dict,
    ):
        value = proposal.get(
            "proposed_parameters"
        )

        if isinstance(
            value,
            dict,
        ):
            proposed_parameters = dict(
                value
            )

    experiment_database_context = (
        build_learning_experiment_database_context(
            current_parameters=(
                current_parameters
            ),
            proposed_parameters=(
                proposed_parameters
            ),
            execution_model=(
                get_execution_model_config()
            ),
            database_path=(
                EXPERIMENT_DATABASE_PATH
            ),
        )
    )

    enriched = deepcopy(
        result
    )

    enriched[
        "experiment_database_context"
    ] = experiment_database_context

    return enriched
