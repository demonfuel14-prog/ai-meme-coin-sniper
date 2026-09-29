"""Deterministic queue for Phase 4 Challenger experiments."""

from typing import Any

from python.experiment_contract import (
    PROPOSAL_STATUS_PROPOSED,
    PROPOSAL_STATUS_TESTING,
)


EXPERIMENT_QUEUE_VERSION = "experiment_queue_v1"


class ChallengerExperimentQueueError(RuntimeError):
    """Raised when the experiment queue is unsafe or ambiguous."""


def _proposal_id(
    proposal: dict[str, Any],
) -> str:
    proposal_id = proposal.get("proposal_id")

    if (
        not isinstance(proposal_id, str)
        or not proposal_id
    ):
        raise ChallengerExperimentQueueError(
            "Queued proposal is missing proposal_id."
        )

    return proposal_id


def _queue_sort_key(
    proposal: dict[str, Any],
) -> tuple[str, str]:
    created_at = proposal.get("created_at")

    if not isinstance(created_at, str):
        created_at = "\uffff"

    return (
        created_at,
        _proposal_id(proposal),
    )


def build_experiment_queue(
    history: list[Any],
    champion_version: str,
) -> dict[str, Any]:
    """Build the single-slot Challenger experiment queue."""

    if not isinstance(history, list):
        raise ChallengerExperimentQueueError(
            "Proposal history must be a list."
        )

    testing = [
        proposal
        for proposal in history
        if isinstance(proposal, dict)
        and proposal.get("status")
        == PROPOSAL_STATUS_TESTING
    ]

    if len(testing) > 1:
        raise ChallengerExperimentQueueError(
            "Multiple simultaneous TESTING "
            "Challenger experiments exist."
        )

    active_proposal = (
        testing[0]
        if testing
        else None
    )

    if (
        active_proposal is not None
        and active_proposal.get(
            "champion_version"
        )
        != champion_version
    ):
        raise ChallengerExperimentQueueError(
            "The Challenger experiment slot is "
            "occupied by a different Champion version."
        )

    queued = [
        proposal
        for proposal in history
        if isinstance(proposal, dict)
        and proposal.get("champion_version")
        == champion_version
        and proposal.get("status")
        == PROPOSAL_STATUS_PROPOSED
    ]

    queued.sort(
        key=_queue_sort_key
    )

    relevant = list(queued)

    if active_proposal is not None:
        relevant.append(active_proposal)

    seen_ids: set[str] = set()

    for proposal in relevant:
        proposal_id = _proposal_id(
            proposal
        )

        if proposal_id in seen_ids:
            raise ChallengerExperimentQueueError(
                "Duplicate active or queued "
                f"proposal ID: {proposal_id}"
            )

        seen_ids.add(proposal_id)

    queued_ids = [
        _proposal_id(proposal)
        for proposal in queued
    ]

    return {
        "queue_version": (
            EXPERIMENT_QUEUE_VERSION
        ),
        "champion_version": champion_version,
        "active_proposal_id": (
            _proposal_id(active_proposal)
            if active_proposal is not None
            else None
        ),
        "active_test_id": (
            active_proposal.get("test_id")
            if active_proposal is not None
            else None
        ),
        "queued_count": len(queued_ids),
        "queued_proposal_ids": queued_ids,
        "next_proposal_id": (
            queued_ids[0]
            if queued_ids
            else None
        ),
    }
