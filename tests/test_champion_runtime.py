import json
from pathlib import Path

import pytest

from python.champion_config_store import (
    build_champion_config,
)
from python.champion_runtime import (
    CHAMPION_RUNTIME_CONFIG_VERSION,
    RUNTIME_SOURCE_CANONICAL,
    RUNTIME_SOURCE_LEGACY,
    ChampionRuntimeConfigError,
    resolve_runtime_champion_config,
)


LEGACY_PARAMETERS = {
    "score_threshold": 65,
    "stop_loss_pct": 7.5,
    "take_profit_pct": 20.0,
}

CANONICAL_PARAMETERS = {
    "score_threshold": 70,
    "stop_loss_pct": 10.0,
    "take_profit_pct": 25.0,
}


def _write_config(path: Path) -> dict:
    record = build_champion_config(
        "strategy_15",
        CANONICAL_PARAMETERS,
    )

    path.write_text(
        json.dumps(
            record,
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )

    return record


def _resolve(path: Path):
    return resolve_runtime_champion_config(
        legacy_champion_version="strategy_14",
        legacy_parameters=LEGACY_PARAMETERS,
        champion_path=path,
    )


def test_canonical_champion_is_runtime_authority(
    tmp_path,
):
    path = tmp_path / "champion_config.json"

    expected = _write_config(path)
    before = path.read_bytes()

    result = _resolve(path)

    assert (
        result["runtime_config_version"]
        == CHAMPION_RUNTIME_CONFIG_VERSION
    )

    assert (
        result["source"]
        == RUNTIME_SOURCE_CANONICAL
    )

    assert (
        result["canonical_config_present"]
        is True
    )

    assert (
        result["champion_version"]
        == "strategy_15"
    )

    assert (
        result["parameters"]
        == CANONICAL_PARAMETERS
    )

    assert (
        result["parameters_fingerprint"]
        == expected["parameters_fingerprint"]
    )

    assert path.read_bytes() == before


def test_missing_store_uses_legacy_fallback(
    tmp_path,
):
    path = tmp_path / "missing.json"

    result = _resolve(path)

    assert (
        result["source"]
        == RUNTIME_SOURCE_LEGACY
    )

    assert (
        result["canonical_config_present"]
        is False
    )

    assert (
        result["champion_version"]
        == "strategy_14"
    )

    assert (
        result["parameters"]
        == LEGACY_PARAMETERS
    )

    assert not path.exists()


def test_canonical_parameters_override_legacy_values(
    tmp_path,
):
    path = tmp_path / "champion_config.json"

    _write_config(path)

    result = _resolve(path)

    assert (
        result["parameters"]
        == CANONICAL_PARAMETERS
    )


def test_corrupt_canonical_store_fails_closed(
    tmp_path,
):
    path = tmp_path / "champion_config.json"

    path.write_text(
        "{broken",
        encoding="utf-8",
    )

    with pytest.raises(
        ChampionRuntimeConfigError
    ):
        _resolve(path)


def test_tampered_canonical_store_fails_closed(
    tmp_path,
):
    path = tmp_path / "champion_config.json"

    record = _write_config(path)

    record["parameters"][
        "score_threshold"
    ] = 75

    path.write_text(
        json.dumps(record),
        encoding="utf-8",
    )

    with pytest.raises(
        ChampionRuntimeConfigError
    ):
        _resolve(path)


def test_runtime_result_is_isolated(
    tmp_path,
):
    path = tmp_path / "champion_config.json"

    _write_config(path)

    first = _resolve(path)

    first["parameters"][
        "score_threshold"
    ] = 5

    second = _resolve(path)

    assert (
        second["parameters"]
        == CANONICAL_PARAMETERS
    )


def test_runtime_never_enables_unsafe_actions(
    tmp_path,
):
    result = _resolve(
        tmp_path / "missing.json"
    )

    assert (
        result[
            "automatic_champion_promotion_allowed"
        ]
        is False
    )

    assert (
        result[
            "unattended_promotion_allowed"
        ]
        is False
    )

    assert (
        result[
            "real_money_execution_allowed"
        ]
        is False
    )

    assert (
        result[
            "automatic_rollback_allowed"
        ]
        is False
    )

    assert (
        result[
            "champion_mutation_performed"
        ]
        is False
    )


def test_runtime_module_has_no_champion_mutation_api():
    source = Path(
        "python/champion_runtime.py"
    ).read_text(
        encoding="utf-8"
    )

    assert (
        "replace_champion_config_atomically"
        not in source
    )

    assert (
        "initialize_champion_config"
        not in source
    )