import json
from copy import deepcopy

import pytest

from python import learning_history


def _record(history_id="learning_test_001"):
    return {
        "version": "learning_history_v1",
        "history_id": history_id,
        "champion_version": "strategy_14",
        "selection_dataset_fingerprint": "a" * 64,
        "result": "NO_PROPOSAL",
    }


def test_missing_history_loads_empty(tmp_path):
    path = tmp_path / "learning_history.json"

    assert (
        learning_history.load_learning_history(path)
        == []
    )


def test_record_survives_reload(tmp_path):
    path = tmp_path / "learning_history.json"
    record = _record()

    assert learning_history.record_learning_history(
        record,
        path,
    ) is True

    assert learning_history.load_learning_history(
        path
    ) == [record]


def test_duplicate_history_id_is_not_appended(
    tmp_path,
):
    path = tmp_path / "learning_history.json"
    record = _record()

    assert learning_history.record_learning_history(
        record,
        path,
    ) is True

    assert learning_history.record_learning_history(
        deepcopy(record),
        path,
    ) is False

    assert learning_history.load_learning_history(
        path
    ) == [record]


def test_different_history_ids_are_appended(
    tmp_path,
):
    path = tmp_path / "learning_history.json"

    first = _record("learning_test_001")
    second = _record("learning_test_002")

    assert learning_history.record_learning_history(
        first,
        path,
    ) is True

    assert learning_history.record_learning_history(
        second,
        path,
    ) is True

    assert learning_history.load_learning_history(
        path
    ) == [first, second]


def test_record_does_not_mutate_input(tmp_path):
    path = tmp_path / "learning_history.json"

    record = _record()
    before = deepcopy(record)

    learning_history.record_learning_history(
        record,
        path,
    )

    assert record == before


def test_corrupt_history_fails_closed(tmp_path):
    path = tmp_path / "learning_history.json"

    corrupt = '{"history": '

    path.write_text(
        corrupt,
        encoding="utf-8",
    )

    with pytest.raises(
        learning_history.LearningHistoryPersistenceError
    ):
        learning_history.load_learning_history(path)

    assert path.read_text(
        encoding="utf-8"
    ) == corrupt


def test_record_does_not_overwrite_corrupt_history(
    tmp_path,
):
    path = tmp_path / "learning_history.json"

    corrupt = '{"broken": '

    path.write_text(
        corrupt,
        encoding="utf-8",
    )

    with pytest.raises(
        learning_history.LearningHistoryPersistenceError
    ):
        learning_history.record_learning_history(
            _record(),
            path,
        )

    assert path.read_text(
        encoding="utf-8"
    ) == corrupt


def test_non_list_history_fails_closed(tmp_path):
    path = tmp_path / "learning_history.json"

    original = {
        "unexpected": "shape",
    }

    path.write_text(
        json.dumps(original),
        encoding="utf-8",
    )

    with pytest.raises(
        learning_history.LearningHistoryPersistenceError
    ):
        learning_history.load_learning_history(path)

    assert json.loads(
        path.read_text(
            encoding="utf-8"
        )
    ) == original


def test_invalid_record_is_rejected_before_write(
    tmp_path,
):
    path = tmp_path / "learning_history.json"

    invalid_records = [
        None,
        [],
        {},
        {"history_id": ""},
        {"history_id": "   "},
        {"history_id": 123},
    ]

    for record in invalid_records:
        with pytest.raises(
            learning_history.LearningHistoryPersistenceError
        ):
            learning_history.record_learning_history(
                record,
                path,
            )

    assert not path.exists()


def test_write_uses_atomic_replace(
    tmp_path,
    monkeypatch,
):
    path = tmp_path / "learning_history.json"

    real_replace = learning_history.os.replace
    replacements = []

    def tracking_replace(source, destination):
        replacements.append(
            (source, destination)
        )

        return real_replace(
            source,
            destination,
        )

    monkeypatch.setattr(
        learning_history.os,
        "replace",
        tracking_replace,
    )

    assert learning_history.record_learning_history(
        _record(),
        path,
    ) is True

    assert len(replacements) == 1

    source, destination = replacements[0]

    assert destination == path
    assert source != path
    assert not source.exists()

    assert learning_history.load_learning_history(
        path
    ) == [_record()]


def _fingerprint(character="a"):
    return character * 64


def _parameters():
    return {
        "score_threshold": 65,
        "stop_loss_pct": 7.5,
        "take_profit_pct": 20.0,
    }


def test_learning_history_id_is_deterministic():
    first = (
        learning_history
        .build_learning_history_id(
            champion_version="strategy_14",
            selection_dataset_fingerprint=(
                _fingerprint()
            ),
            current_parameters=(
                _parameters()
            ),
        )
    )

    second = (
        learning_history
        .build_learning_history_id(
            champion_version="strategy_14",
            selection_dataset_fingerprint=(
                _fingerprint()
            ),
            current_parameters={
                "take_profit_pct": 20.0,
                "score_threshold": 65,
                "stop_loss_pct": 7.5,
            },
        )
    )

    assert first == second

    assert first.startswith(
        "learning_"
    )

    digest = first.removeprefix(
        "learning_"
    )

    assert len(digest) == 64

    int(
        digest,
        16,
    )


def test_learning_history_id_changes_with_champion():
    first = (
        learning_history
        .build_learning_history_id(
            champion_version="strategy_14",
            selection_dataset_fingerprint=(
                _fingerprint()
            ),
            current_parameters=(
                _parameters()
            ),
        )
    )

    second = (
        learning_history
        .build_learning_history_id(
            champion_version="strategy_15",
            selection_dataset_fingerprint=(
                _fingerprint()
            ),
            current_parameters=(
                _parameters()
            ),
        )
    )

    assert first != second


def test_learning_history_id_changes_with_dataset():
    first = (
        learning_history
        .build_learning_history_id(
            champion_version="strategy_14",
            selection_dataset_fingerprint=(
                _fingerprint("a")
            ),
            current_parameters=(
                _parameters()
            ),
        )
    )

    second = (
        learning_history
        .build_learning_history_id(
            champion_version="strategy_14",
            selection_dataset_fingerprint=(
                _fingerprint("b")
            ),
            current_parameters=(
                _parameters()
            ),
        )
    )

    assert first != second


def test_learning_history_id_changes_with_parameters():
    first_parameters = (
        _parameters()
    )

    second_parameters = (
        _parameters()
    )

    second_parameters[
        "score_threshold"
    ] = 70

    first = (
        learning_history
        .build_learning_history_id(
            champion_version="strategy_14",
            selection_dataset_fingerprint=(
                _fingerprint()
            ),
            current_parameters=(
                first_parameters
            ),
        )
    )

    second = (
        learning_history
        .build_learning_history_id(
            champion_version="strategy_14",
            selection_dataset_fingerprint=(
                _fingerprint()
            ),
            current_parameters=(
                second_parameters
            ),
        )
    )

    assert first != second


@pytest.mark.parametrize(
    "champion_version",
    [
        "",
        "   ",
        None,
        14,
    ],
)
def test_learning_history_id_rejects_invalid_champion(
    champion_version,
):
    with pytest.raises(
        learning_history
        .LearningHistoryPersistenceError
    ):
        learning_history.build_learning_history_id(
            champion_version=champion_version,
            selection_dataset_fingerprint=(
                _fingerprint()
            ),
            current_parameters=(
                _parameters()
            ),
        )


@pytest.mark.parametrize(
    "fingerprint",
    [
        "",
        "a" * 63,
        "a" * 65,
        "g" * 64,
        "A" * 64,
        None,
    ],
)
def test_learning_history_id_rejects_invalid_fingerprint(
    fingerprint,
):
    with pytest.raises(
        learning_history
        .LearningHistoryPersistenceError
    ):
        learning_history.build_learning_history_id(
            champion_version="strategy_14",
            selection_dataset_fingerprint=(
                fingerprint
            ),
            current_parameters=(
                _parameters()
            ),
        )


@pytest.mark.parametrize(
    "parameters",
    [
        None,
        [],
        "parameters",
        {
            "score_threshold": float("nan"),
        },
        {
            "score_threshold": float("inf"),
        },
    ],
)
def test_learning_history_id_rejects_invalid_parameters(
    parameters,
):
    with pytest.raises(
        learning_history
        .LearningHistoryPersistenceError
    ):
        learning_history.build_learning_history_id(
            champion_version="strategy_14",
            selection_dataset_fingerprint=(
                _fingerprint()
            ),
            current_parameters=parameters,
        )


def test_history_id_lookup_survives_reload(
    tmp_path,
):
    path = (
        tmp_path
        / "learning_history.json"
    )

    history_id = (
        learning_history
        .build_learning_history_id(
            champion_version="strategy_14",
            selection_dataset_fingerprint=(
                _fingerprint()
            ),
            current_parameters=(
                _parameters()
            ),
        )
    )

    record = _record(
        history_id
    )

    assert (
        learning_history
        .record_learning_history(
            record,
            path,
        )
        is True
    )

    assert (
        learning_history
        .learning_history_contains(
            history_id,
            path,
        )
        is True
    )

    assert (
        learning_history
        .learning_history_contains(
            "learning_" + ("f" * 64),
            path,
        )
        is False
    )


def test_history_lookup_fails_closed_on_corruption(
    tmp_path,
):
    path = (
        tmp_path
        / "learning_history.json"
    )

    corrupt = '{"broken": '

    path.write_text(
        corrupt,
        encoding="utf-8",
    )

    with pytest.raises(
        learning_history
        .LearningHistoryPersistenceError
    ):
        learning_history.learning_history_contains(
            "learning_" + ("a" * 64),
            path,
        )

    assert (
        path.read_text(
            encoding="utf-8"
        )
        == corrupt
    )
