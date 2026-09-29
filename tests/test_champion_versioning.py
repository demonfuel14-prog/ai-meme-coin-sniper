import pytest

from python.champion_versioning import (
    CHAMPION_VERSIONING_VERSION,
    ChampionVersionError,
    generate_next_champion_version,
    resolve_promotion_target_version,
)


def test_versioning_contract_version():
    assert (
        CHAMPION_VERSIONING_VERSION
        == "champion_versioning_v1"
    )


def test_generates_next_strategy_version():
    assert (
        generate_next_champion_version(
            "strategy_14"
        )
        == "strategy_15"
    )


def test_generation_is_deterministic():
    first = generate_next_champion_version(
        "strategy_14"
    )
    second = generate_next_champion_version(
        "strategy_14"
    )

    assert first == second == "strategy_15"


@pytest.mark.parametrize(
    "version",
    [
        "",
        " strategy_14",
        "strategy_14 ",
        "strategy_0",
        "strategy_-1",
        "strategy_candidate",
        "strategy_14_candidate",
        "STRATEGY_14",
        None,
    ],
)
def test_malformed_champion_versions_fail_closed(
    version,
):
    with pytest.raises(ChampionVersionError):
        generate_next_champion_version(
            version
        )


def test_new_request_resolves_explicit_target():
    request = {
        "from_champion_version": "strategy_14",
        "candidate_version": "strategy_14_candidate",
        "target_champion_version": "strategy_15",
    }

    assert (
        resolve_promotion_target_version(request)
        == "strategy_15"
    )


def test_tampered_explicit_target_fails_closed():
    request = {
        "from_champion_version": "strategy_14",
        "candidate_version": "strategy_14_candidate",
        "target_champion_version": "strategy_99",
    }

    assert (
        resolve_promotion_target_version(request)
        is None
    )


def test_candidate_identity_does_not_control_target():
    request = {
        "from_champion_version": "strategy_14",
        "candidate_version": "arbitrary_test_identity",
        "target_champion_version": "strategy_15",
    }

    assert (
        resolve_promotion_target_version(request)
        == "strategy_15"
    )


def test_legacy_request_keeps_original_target():
    request = {
        "from_champion_version": "strategy_14",
        "candidate_version": "strategy_14_candidate",
    }

    assert (
        resolve_promotion_target_version(request)
        == "strategy_14_candidate"
    )


def test_new_request_with_malformed_source_fails_closed():
    request = {
        "from_champion_version": "legacy_custom_name",
        "candidate_version": "candidate_x",
        "target_champion_version": "strategy_15",
    }

    assert (
        resolve_promotion_target_version(request)
        is None
    )
