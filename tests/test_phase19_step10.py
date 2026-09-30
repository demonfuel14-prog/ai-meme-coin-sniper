from python.phase19_acceptance import execution_acceptance_checks


def test_full_fill_happy_path_is_accepted():
    checks = {item.name: item.passed for item in execution_acceptance_checks()}
    assert checks["execution_full_fill"] is True
    assert checks["execution_reconciliation"] is True