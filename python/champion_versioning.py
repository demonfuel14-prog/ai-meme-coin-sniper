from __future__ import annotations

import re
from typing import Any, Mapping


CHAMPION_VERSIONING_VERSION = "champion_versioning_v1"

_CHAMPION_VERSION_PATTERN = re.compile(
    r"^strategy_([1-9][0-9]*)$"
)


class ChampionVersionError(RuntimeError):
    """Raised when a deterministic Champion version is invalid."""


def generate_next_champion_version(
    from_champion_version: str,
) -> str:
    """Generate the one deterministic successor to a Champion."""

    if (
        not isinstance(from_champion_version, str)
        or not from_champion_version
        or from_champion_version
        != from_champion_version.strip()
    ):
        raise ChampionVersionError(
            "Champion version must be a non-empty "
            "trimmed string."
        )

    match = _CHAMPION_VERSION_PATTERN.fullmatch(
        from_champion_version
    )

    if match is None:
        raise ChampionVersionError(
            "Champion version must use strategy_N format."
        )

    number = int(match.group(1))

    return f"strategy_{number + 1}"


def resolve_promotion_target_version(
    promotion_request: Mapping[str, Any],
) -> str | None:
    """Resolve new deterministic targets while preserving legacy requests.

    Requests created before Phase 5 Step 13 do not contain
    target_champion_version. Those requests retain their original
    candidate_version target so restart/replay behavior is not rewritten.

    New requests explicitly persist target_champion_version and must match
    the deterministic successor of from_champion_version.
    """

    if not isinstance(promotion_request, Mapping):
        return None

    explicit_target = promotion_request.get(
        "target_champion_version"
    )

    if explicit_target is None:
        legacy_target = promotion_request.get(
            "candidate_version"
        )

        if (
            isinstance(legacy_target, str)
            and legacy_target
            and legacy_target
            == legacy_target.strip()
        ):
            return legacy_target

        return None

    if (
        not isinstance(explicit_target, str)
        or not explicit_target
        or explicit_target
        != explicit_target.strip()
    ):
        return None

    try:
        expected = generate_next_champion_version(
            promotion_request.get(
                "from_champion_version"
            )
        )
    except ChampionVersionError:
        return None

    if explicit_target != expected:
        return None

    return explicit_target
