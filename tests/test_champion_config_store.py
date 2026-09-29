import json
import os

import pytest

from python import champion_config_store
from python.champion_config_store import (
    CHAMPION_CONFIG_STORE_VERSION,
    ChampionConfigStoreError,
    build_champion_config,
    build_parameter_fingerprint,
    initialize_champion_config,
    load_champion_config,
    validate_champion_config,
)


PARAMETERS = {
    "score_threshold": 65,
    "stop_loss_pct": 7.5,
    "take_profit_pct": 20.0,
}


def test_builds_complete_canonical_record():
    record = build_champion_config(
        "strategy_14",
        PARAMETERS,
    )

    assert record["store_version"] == (
        CHAMPION_CONFIG_STORE_VERSION
    )

    assert (
        record["champion_version"]
        == "strategy_14"
    )

    assert record["parameters"] == PARAMETERS

    assert (
        record["parameters_fingerprint"]
        == build_parameter_fingerprint(
            PARAMETERS
        )
    )

    assert len(
        record["parameters_fingerprint"]
    ) == 64


def test_fingerprint_is_deterministic():
    reordered = {
        "take_profit_pct": 20.0,
        "score_threshold": 65,
        "stop_loss_pct": 7.5,
    }

    assert build_parameter_fingerprint(
        PARAMETERS
    ) == build_parameter_fingerprint(
        reordered
    )


def test_missing_parameter_fails_closed():
    with pytest.raises(
        ChampionConfigStoreError
    ):
        build_champion_config(
            "strategy_14",
            {
                "score_threshold": 65,
                "stop_loss_pct": 7.5,
            },
        )


def test_unknown_parameter_fails_closed():
    invalid = dict(PARAMETERS)
    invalid["unknown_parameter"] = 123

    with pytest.raises(
        ChampionConfigStoreError
    ):
        build_champion_config(
            "strategy_14",
            invalid,
        )


@pytest.mark.parametrize(
    "version",
    [
        "",
        " ",
        " strategy_14",
        "strategy_14 ",
        None,
        14,
    ],
)
def test_invalid_champion_version_fails_closed(
    version,
):
    with pytest.raises(
        ChampionConfigStoreError
    ):
        build_champion_config(
            version,
            PARAMETERS,
        )


def test_initialize_and_load_round_trip(
    tmp_path,
):
    path = (
        tmp_path
        / "champion_config.json"
    )

    created = initialize_champion_config(
        "strategy_14",
        PARAMETERS,
        path=path,
    )

    loaded = load_champion_config(
        path
    )

    assert loaded == created

    persisted = json.loads(
        path.read_text(
            encoding="utf-8"
        )
    )

    assert persisted == created


def test_identical_initialization_is_idempotent(
    tmp_path,
):
    path = (
        tmp_path
        / "champion_config.json"
    )

    first = initialize_champion_config(
        "strategy_14",
        PARAMETERS,
        path=path,
    )

    original_bytes = path.read_bytes()

    second = initialize_champion_config(
        "strategy_14",
        PARAMETERS,
        path=path,
    )

    assert second == first
    assert path.read_bytes() == original_bytes


def test_conflicting_initialization_fails_closed(
    tmp_path,
):
    path = (
        tmp_path
        / "champion_config.json"
    )

    initialize_champion_config(
        "strategy_14",
        PARAMETERS,
        path=path,
    )

    original = path.read_bytes()

    changed = dict(PARAMETERS)
    changed["score_threshold"] = 70

    with pytest.raises(
        ChampionConfigStoreError
    ):
        initialize_champion_config(
            "strategy_15",
            changed,
            path=path,
        )

    assert path.read_bytes() == original


def test_corrupt_json_fails_closed(
    tmp_path,
):
    path = (
        tmp_path
        / "champion_config.json"
    )

    corrupt = '{"broken": '

    path.write_text(
        corrupt,
        encoding="utf-8",
    )

    with pytest.raises(
        ChampionConfigStoreError
    ):
        load_champion_config(
            path
        )

    assert (
        path.read_text(
            encoding="utf-8"
        )
        == corrupt
    )


def test_modified_parameters_fail_integrity_check(
    tmp_path,
):
    path = (
        tmp_path
        / "champion_config.json"
    )

    record = build_champion_config(
        "strategy_14",
        PARAMETERS,
    )

    record["parameters"][
        "score_threshold"
    ] = 70

    path.write_text(
        json.dumps(
            record,
            indent=2,
        ),
        encoding="utf-8",
    )

    with pytest.raises(
        ChampionConfigStoreError
    ):
        load_champion_config(
            path
        )


def test_extra_schema_field_fails_closed():
    record = build_champion_config(
        "strategy_14",
        PARAMETERS,
    )

    record["unexpected"] = True

    with pytest.raises(
        ChampionConfigStoreError
    ):
        validate_champion_config(
            record
        )


def test_load_returns_isolated_copy(
    tmp_path,
):
    path = (
        tmp_path
        / "champion_config.json"
    )

    initialize_champion_config(
        "strategy_14",
        PARAMETERS,
        path=path,
    )

    first = load_champion_config(
        path
    )

    first["parameters"][
        "score_threshold"
    ] = 80

    second = load_champion_config(
        path
    )

    assert (
        second["parameters"][
            "score_threshold"
        ]
        == 65
    )


def test_initial_write_uses_atomic_replace(
    tmp_path,
    monkeypatch,
):
    path = (
        tmp_path
        / "champion_config.json"
    )

    replacements = []
    real_replace = os.replace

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
        champion_config_store.os,
        "replace",
        tracking_replace,
    )

    initialize_champion_config(
        "strategy_14",
        PARAMETERS,
        path=path,
    )

    assert len(replacements) == 1

    source, destination = (
        replacements[0]
    )

    assert destination == path
    assert source != path
    assert not source.exists()


def test_failed_atomic_replace_leaves_no_config(
    tmp_path,
    monkeypatch,
):
    path = (
        tmp_path
        / "champion_config.json"
    )

    def failing_replace(
        source,
        destination,
    ):
        raise OSError(
            "simulated replace failure"
        )

    monkeypatch.setattr(
        champion_config_store.os,
        "replace",
        failing_replace,
    )

    with pytest.raises(
        ChampionConfigStoreError
    ):
        initialize_champion_config(
            "strategy_14",
            PARAMETERS,
            path=path,
        )

    assert not path.exists()

    temp_files = list(
        tmp_path.glob(
            ".champion_config.json.*.tmp"
        )
    )

    assert temp_files == []


def test_missing_store_returns_none(
    tmp_path,
):
    path = (
        tmp_path
        / "champion_config.json"
    )

    assert load_champion_config(
        path
    ) is None