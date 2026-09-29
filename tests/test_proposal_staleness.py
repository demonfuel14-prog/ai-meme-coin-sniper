import inspect
import json
import os

import pytest

from python.champion_config_store import (
    build_champion_config,
)
from python.champion_promotion_transaction import (
    execute_atomic_champion_promotion,
)
import python.proposal_staleness as proposal_staleness
from python.proposal_staleness import (
    PROPOSAL_STALENESS_VERSION,
    PROPOSAL_STATUS_PROMOTED,
    PROPOSAL_STATUS_STALE_CHAMPION,
    ProposalStalenessError,
    reconcile_stale_proposals_after_promotion,
)


OLD = {
    "score_threshold": 65,
    "stop_loss_pct": 7.5,
    "take_profit_pct": 20.0,
}

NEW = {
    "score_threshold": 70,
    "stop_loss_pct": 7.5,
    "take_profit_pct": 20.0,
}


def _champion():
    return build_champion_config(
        "strategy_14_candidate",
        NEW,
    )


def _proposal(
    proposal_id,
    status,
    *,
    champion_version="strategy_14",
    current=None,
    proposed=None,
    target="strategy_14_candidate",
):
    return {
        "proposal_id": proposal_id,
        "created_at": (
            "2026-09-29T00:00:00+00:00"
        ),
        "status": status,
        "champion_version": (
            champion_version
        ),
        "proposed_challenger_version": (
            target
        ),
        "current_parameters": dict(
            OLD
            if current is None
            else current
        ),
        "proposed_parameters": dict(
            {
                "score_threshold": 70,
            }
            if proposed is None
            else proposed
        ),
        "reasons": ["test"],
        "evidence": {
            "ready": True,
        },
        "automatic_promotion_allowed": False,
    }


def _write(path, items):
    path.write_text(
        json.dumps(
            items,
            indent=2,
        ),
        encoding="utf-8",
    )


def _run(path):
    return (
        reconcile_stale_proposals_after_promotion(
            current_champion=_champion(),
            promoted_proposal_id="promoted",
            path=path,
        )
    )


def test_version_is_frozen():
    assert (
        PROPOSAL_STALENESS_VERSION
        == "proposal_staleness_v1"
    )


def test_missing_history_is_safe_noop(
    tmp_path,
):
    result = _run(
        tmp_path / "missing.json"
    )

    assert (
        result["history_present"]
        is False
    )

    assert (
        result["history_changed"]
        is False
    )


def test_promoted_and_old_proposed_reconciled(
    tmp_path,
):
    path = (
        tmp_path
        / "history.json"
    )

    _write(
        path,
        [
            _proposal(
                "promoted",
                "ACCEPTED_PENDING_PROMOTION",
            ),
            _proposal(
                "old_pending",
                "PROPOSED",
            ),
        ],
    )

    result = _run(
        path
    )

    history = json.loads(
        path.read_text(
            encoding="utf-8"
        )
    )

    assert (
        result["promoted_proposals"]
        == 1
    )

    assert (
        result["stale_proposals"]
        == 1
    )

    assert (
        history[0]["status"]
        == PROPOSAL_STATUS_PROMOTED
    )

    assert (
        history[1]["status"]
        == PROPOSAL_STATUS_STALE_CHAMPION
    )

    assert (
        history[1][
            "superseded_by_champion_version"
        ]
        == "strategy_14_candidate"
    )


def test_current_champion_proposal_stays_eligible(
    tmp_path,
):
    path = (
        tmp_path
        / "history.json"
    )

    _write(
        path,
        [
            _proposal(
                "promoted",
                "ACCEPTED_PENDING_PROMOTION",
            ),
            _proposal(
                "current",
                "PROPOSED",
                champion_version=(
                    "strategy_14_candidate"
                ),
                current=NEW,
                proposed={
                    "score_threshold": 75,
                },
                target=(
                    "strategy_14_candidate_candidate"
                ),
            ),
        ],
    )

    _run(
        path
    )

    history = json.loads(
        path.read_text(
            encoding="utf-8"
        )
    )

    assert (
        history[1]["status"]
        == "PROPOSED"
    )


def test_other_old_accepted_proposal_becomes_stale(
    tmp_path,
):
    path = (
        tmp_path
        / "history.json"
    )

    _write(
        path,
        [
            _proposal(
                "promoted",
                "ACCEPTED_PENDING_PROMOTION",
            ),
            _proposal(
                "other_accepted",
                "ACCEPTED_PENDING_PROMOTION",
                proposed={
                    "score_threshold": 75,
                },
                target="other_candidate",
            ),
        ],
    )

    result = _run(
        path
    )

    history = json.loads(
        path.read_text(
            encoding="utf-8"
        )
    )

    assert (
        result["stale_proposals"]
        == 1
    )

    assert (
        history[1]["status"]
        == PROPOSAL_STATUS_STALE_CHAMPION
    )


def test_testing_proposal_deferred_to_step12(
    tmp_path,
):
    path = (
        tmp_path
        / "history.json"
    )

    _write(
        path,
        [
            _proposal(
                "promoted",
                "ACCEPTED_PENDING_PROMOTION",
            ),
            _proposal(
                "old_test",
                "TESTING",
            ),
        ],
    )

    result = _run(
        path
    )

    history = json.loads(
        path.read_text(
            encoding="utf-8"
        )
    )

    assert (
        result[
            "testing_proposals_deferred"
        ]
        == 1
    )

    assert (
        history[1]["status"]
        == "TESTING"
    )


def test_terminal_history_is_not_rewritten(
    tmp_path,
):
    path = (
        tmp_path
        / "history.json"
    )

    rejected = _proposal(
        "rejected",
        "REJECTED",
    )

    _write(
        path,
        [
            _proposal(
                "promoted",
                "ACCEPTED_PENDING_PROMOTION",
            ),
            rejected,
        ],
    )

    _run(
        path
    )

    history = json.loads(
        path.read_text(
            encoding="utf-8"
        )
    )

    assert history[1] == rejected


def test_reconciliation_is_idempotent(
    tmp_path,
):
    path = (
        tmp_path
        / "history.json"
    )

    _write(
        path,
        [
            _proposal(
                "promoted",
                "ACCEPTED_PENDING_PROMOTION",
            ),
            _proposal(
                "old_pending",
                "PROPOSED",
            ),
        ],
    )

    first = _run(
        path
    )

    first_bytes = (
        path.read_bytes()
    )

    second = _run(
        path
    )

    second_bytes = (
        path.read_bytes()
    )

    assert (
        first["history_changed"]
        is True
    )

    assert (
        second["history_changed"]
        is False
    )

    assert (
        first_bytes
        == second_bytes
    )


def test_wrong_promoted_target_fails_closed(
    tmp_path,
):
    path = (
        tmp_path
        / "history.json"
    )

    _write(
        path,
        [
            _proposal(
                "promoted",
                "ACCEPTED_PENDING_PROMOTION",
                target="wrong_target",
            ),
        ],
    )

    original = (
        path.read_bytes()
    )

    with pytest.raises(
        ProposalStalenessError
    ):
        _run(
            path
        )

    assert (
        path.read_bytes()
        == original
    )


def test_malformed_history_fails_closed(
    tmp_path,
):
    path = (
        tmp_path
        / "history.json"
    )

    path.write_text(
        '{"not": "a list"}',
        encoding="utf-8",
    )

    with pytest.raises(
        ProposalStalenessError
    ):
        _run(
            path
        )


def test_atomic_replace_is_used(
    tmp_path,
    monkeypatch,
):
    path = (
        tmp_path
        / "history.json"
    )

    _write(
        path,
        [
            _proposal(
                "promoted",
                "ACCEPTED_PENDING_PROMOTION",
            ),
        ],
    )

    replacements = []

    real_replace = (
        os.replace
    )

    def tracking_replace(
        source,
        destination,
    ):
        replacements.append(
            (
                source,
                destination,
            )
        )

        return real_replace(
            source,
            destination,
        )

    monkeypatch.setattr(
        proposal_staleness.os,
        "replace",
        tracking_replace,
    )

    _run(
        path
    )

    assert (
        len(replacements)
        == 1
    )

    assert (
        replacements[0][1]
        == path
    )


def test_transaction_executor_has_both_reconciliation_paths():
    source = inspect.getsource(
        execute_atomic_champion_promotion
    )

    assert (
        "proposal_history_path=None"
        in source
    )

    assert (
        source.count(
            "reconcile_stale_proposals_after_promotion("
        )
        == 2
    )

    assert (
        "Completed promotion replay could not "
        in source
    )

    assert (
        "reconcile stale proposals."
        in source
    )

    assert (
        "Champion promotion completed but stale "
        in source
    )

    assert (
        "proposal reconciliation failed."
        in source
    )


@pytest.mark.parametrize(
    "field",
    [
        (
            "automatic_champion_"
            "promotion_allowed"
        ),
        "unattended_promotion_allowed",
        "real_money_execution_allowed",
        "automatic_rollback_allowed",
    ],
)
def test_safety_boundaries_remain_false(
    tmp_path,
    field,
):
    result = _run(
        tmp_path
        / "missing.json"
    )

    assert (
        result[field]
        is False
    )
