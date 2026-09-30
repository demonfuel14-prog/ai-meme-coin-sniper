from dataclasses import dataclass


REGIME_TRANSITION_STRESS_VERSION = (
    "regime_transition_stress_v1"
)

VALID_REGIMES = frozenset(
    {
        "calm",
        "normal",
        "volatile",
        "crash",
    }
)

SEVERITY = {
    "calm": 0.25,
    "normal": 1.0,
    "volatile": 2.0,
    "crash": 4.0,
}


@dataclass(frozen=True)
class RegimeTransitionReport:
    observations: int
    transitions: int
    regimes_seen: tuple[str, ...]
    max_severity: float


def evaluate_regime_transitions(
    regimes,
) -> RegimeTransitionReport:
    regimes = tuple(
        regimes
    )

    if (
        not regimes
        or any(
            regime not in VALID_REGIMES
            for regime in regimes
        )
    ):
        raise ValueError(
            "invalid regime sequence"
        )

    transitions = sum(
        first != second
        for first, second
        in zip(
            regimes,
            regimes[1:],
        )
    )

    seen = tuple(
        dict.fromkeys(
            regimes
        )
    )

    return RegimeTransitionReport(
        observations=len(regimes),
        transitions=transitions,
        regimes_seen=seen,
        max_severity=max(
            SEVERITY[regime]
            for regime in regimes
        ),
    )
