from python.phase19_acceptance import execution_acceptance_checks


def test_partial_reject_timeout_and_cancel_matrix_is_accepted():
    checks = {item.name: item.passed for item in execution_acceptance_checks()}
    for name in (
        "execution_partial_fill",
        "execution_rejection",
        "execution_timeout",
        "execution_cancel",
    ):
        assert checks[name] is True