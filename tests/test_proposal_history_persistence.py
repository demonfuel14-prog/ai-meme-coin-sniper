import json
import os

import pytest

from python import strategy_proposals


def _valid_proposal():
    return {
        "proposal_id": "proposal_test_001",
        "champion_version": "strategy_14",
        "status": "PROPOSED",
        "current_parameters": {
            "score_threshold": 65,
            "stop_loss_pct": 7.5,
            "take_profit_pct": 20.0,
        },
        "proposed_parameters": {
            "score_threshold": 70,
        },
    }


def _use_history_path(
    monkeypatch,
    path,
):
    monkeypatch.setattr(
        strategy_proposals,
        "PROPOSAL_HISTORY_PATH",
        path,
    )


def test_missing_proposal_history_remains_compatible(
    tmp_path,
    monkeypatch,
):
    path = (
        tmp_path
        / "strategy_proposal_history.json"
    )

    _use_history_path(
        monkeypatch,
        path,
    )

    assert (
        strategy_proposals
        .active_proposal_exists(
            "strategy_14"
        )
        is False
    )

    assert not path.exists()


def test_legacy_proposal_list_remains_readable(
    tmp_path,
    monkeypatch,
):
    path = (
        tmp_path
        / "strategy_proposal_history.json"
    )

    legacy = [
        {
            "proposal_id": "legacy_001",
            "champion_version": "strategy_14",
            "status": "TESTING",
        }
    ]

    original = json.dumps(
        legacy,
        indent=2,
    )

    path.write_text(
        original,
        encoding="utf-8",
    )

    _use_history_path(
        monkeypatch,
        path,
    )

    assert (
        strategy_proposals
        .active_proposal_exists(
            "strategy_14"
        )
        is True
    )

    assert (
        path.read_text(
            encoding="utf-8"
        )
        == original
    )


def test_corrupt_history_active_check_fails_closed(
    tmp_path,
    monkeypatch,
):
    path = (
        tmp_path
        / "strategy_proposal_history.json"
    )

    corrupt = '{"broken": '

    path.write_text(
        corrupt,
        encoding="utf-8",
    )

    _use_history_path(
        monkeypatch,
        path,
    )

    with pytest.raises(
        strategy_proposals
        .StrategyProposalPersistenceError
    ):
        strategy_proposals.active_proposal_exists(
            "strategy_14"
        )

    assert (
        path.read_text(
            encoding="utf-8"
        )
        == corrupt
    )


def test_corrupt_history_duplicate_check_fails_closed(
    tmp_path,
    monkeypatch,
):
    path = (
        tmp_path
        / "strategy_proposal_history.json"
    )

    corrupt = '{"broken": '

    path.write_text(
        corrupt,
        encoding="utf-8",
    )

    _use_history_path(
        monkeypatch,
        path,
    )

    with pytest.raises(
        strategy_proposals
        .StrategyProposalPersistenceError
    ):
        strategy_proposals.proposal_already_exists(
            _valid_proposal()
        )

    assert (
        path.read_text(
            encoding="utf-8"
        )
        == corrupt
    )


def test_save_does_not_overwrite_corrupt_history(
    tmp_path,
    monkeypatch,
):
    path = (
        tmp_path
        / "strategy_proposal_history.json"
    )

    corrupt = '{"broken": '

    path.write_text(
        corrupt,
        encoding="utf-8",
    )

    _use_history_path(
        monkeypatch,
        path,
    )

    with pytest.raises(
        strategy_proposals
        .StrategyProposalPersistenceError
    ):
        strategy_proposals.save_proposal(
            _valid_proposal()
        )

    assert (
        path.read_text(
            encoding="utf-8"
        )
        == corrupt
    )


def test_non_list_history_active_check_fails_closed(
    tmp_path,
    monkeypatch,
):
    path = (
        tmp_path
        / "strategy_proposal_history.json"
    )

    original = {
        "unexpected": "shape",
    }

    path.write_text(
        json.dumps(
            original
        ),
        encoding="utf-8",
    )

    _use_history_path(
        monkeypatch,
        path,
    )

    with pytest.raises(
        strategy_proposals
        .StrategyProposalPersistenceError
    ):
        strategy_proposals.active_proposal_exists(
            "strategy_14"
        )

    assert json.loads(
        path.read_text(
            encoding="utf-8"
        )
    ) == original


def test_non_list_history_save_fails_closed(
    tmp_path,
    monkeypatch,
):
    path = (
        tmp_path
        / "strategy_proposal_history.json"
    )

    original = {
        "unexpected": "shape",
    }

    path.write_text(
        json.dumps(
            original
        ),
        encoding="utf-8",
    )

    _use_history_path(
        monkeypatch,
        path,
    )

    with pytest.raises(
        strategy_proposals
        .StrategyProposalPersistenceError
    ):
        strategy_proposals.save_proposal(
            _valid_proposal()
        )

    assert json.loads(
        path.read_text(
            encoding="utf-8"
        )
    ) == original


def test_proposal_save_uses_atomic_replace(
    tmp_path,
    monkeypatch,
):
    path = (
        tmp_path
        / "strategy_proposal_history.json"
    )

    real_replace = os.replace
    replacements = []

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
        strategy_proposals.os,
        "replace",
        tracking_replace,
    )

    strategy_proposals._save_json(
        path,
        [
            {
                "proposal_id": "atomic_test",
            }
        ],
    )

    assert len(
        replacements
    ) == 1

    source, destination = (
        replacements[0]
    )

    assert destination == path
    assert source != path
    assert not source.exists()

    assert json.loads(
        path.read_text(
            encoding="utf-8"
        )
    ) == [
        {
            "proposal_id": "atomic_test",
        }
    ]


def test_failed_atomic_replace_preserves_original(
    tmp_path,
    monkeypatch,
):
    path = (
        tmp_path
        / "strategy_proposal_history.json"
    )

    original = (
        '[\n'
        '  {\n'
        '    "proposal_id": "legacy_001"\n'
        '  }\n'
        ']\n'
    )

    path.write_text(
        original,
        encoding="utf-8",
    )

    names_before = {
        item.name
        for item in tmp_path.iterdir()
    }

    def failing_replace(
        source,
        destination,
    ):
        raise OSError(
            "simulated replace failure"
        )

    monkeypatch.setattr(
        strategy_proposals.os,
        "replace",
        failing_replace,
    )

    with pytest.raises(
        strategy_proposals
        .StrategyProposalPersistenceError
    ):
        strategy_proposals._save_json(
            path,
            [
                {
                    "proposal_id": "new_001",
                }
            ],
        )

    assert (
        path.read_text(
            encoding="utf-8"
        )
        == original
    )

    names_after = {
        item.name
        for item in tmp_path.iterdir()
    }

    assert names_after == names_before
