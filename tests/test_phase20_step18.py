from python.phase20_safety_review import final_safety_review, phase20_status


def test_final_safety_review_accepts_paper_only_and_never_authorizes_live_transition():
    report = final_safety_review()
    assert report.ready is True
    assert report.status == "paper_only_accepted"
    assert report.checks_failed == 0
    assert report.checks_total >= 25
    status = phase20_status()
    assert status["ready"] is True
    assert status["paper_only_release_accepted"] is True
    assert status["live_transition_authorized"] is False
    assert status["wallet_integration_allowed"] is False
    assert status["transaction_signing_allowed"] is False
    assert status["funding_allowed"] is False
    assert status["live_order_submission_allowed"] is False
    assert status["real_money_execution_allowed"] is False