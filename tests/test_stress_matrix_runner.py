from python.stress_matrix_runner import (
    build_stress_matrix,
    run_stress_matrix,
)


def test_matrix_preserves_all_cases_without_selection():
    cases = build_stress_matrix(
        {
            "fee": (
                1,
                2,
            ),
            "slippage": (
                1,
                3,
            ),
        }
    )

    outcomes = run_stress_matrix(
        cases,
        lambda parameters: (
            parameters["fee"]
            * parameters["slippage"]
        ),
    )

    assert len(cases) == 4

    assert [
        outcome.case_id
        for outcome in outcomes
    ] == [
        case.case_id
        for case in cases
    ]
