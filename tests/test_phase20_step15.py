from python.phase20_safety_review import manual_review_evidence


def test_manual_review_evidence_closes_only_paper_roadmap():
    evidence = manual_review_evidence()
    assert evidence["review_scope"] == "paper_only_release"
    assert evidence["paper_only_release_accepted"] is True
    assert evidence["live_transition_authorized"] is False
    assert evidence["wallet_review_performed"] is False
    assert evidence["private_key_review_performed"] is False
    assert evidence["funding_review_performed"] is False
    assert evidence["live_exchange_review_performed"] is False