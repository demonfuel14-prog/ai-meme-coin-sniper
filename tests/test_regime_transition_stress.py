from python.regime_transition_stress import (
    evaluate_regime_transitions,
)


def test_regime_transitions_are_counted():
    result = evaluate_regime_transitions(
        [
            "normal",
            "normal",
            "volatile",
            "crash",
            "normal",
        ]
    )

    assert result.transitions == 3
    assert result.max_severity == 4
