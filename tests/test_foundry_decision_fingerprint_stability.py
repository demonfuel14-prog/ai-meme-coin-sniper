from types import SimpleNamespace

from python.foundry_live_research import _decision_fingerprint


def test_decision_fingerprint_is_stable_when_later_bundle_evidence_changes():
    opportunity = SimpleNamespace(
        opportunity_id="opp_test",
        correlation_group_id="correlation_test",
        token_address="token",
        observed_at="2026-10-03T20:00:00Z",
        anchor_evidence_id="evidence_anchor",
        features={"liquidity_usd": 50000.0, "score": 65},
        feature_available_at={
            "liquidity_usd": "2026-10-03T20:00:00Z",
            "score": "2026-10-03T20:00:00Z",
        },
    )

    before = _decision_fingerprint(opportunity)

    # Later correlated/outcome evidence is deliberately not part of the
    # decision-time opportunity object or its candidate-consumption identity.
    later_bundle = {
        "counterfactual_evidence_ids": ["later_1"],
        "realized_outcome_evidence_ids": ["later_2"],
    }
    assert later_bundle
    after = _decision_fingerprint(opportunity)

    assert before == after


def test_decision_fingerprint_changes_when_decision_features_change():
    base = dict(
        opportunity_id="opp_test",
        correlation_group_id="correlation_test",
        token_address="token",
        observed_at="2026-10-03T20:00:00Z",
        anchor_evidence_id="evidence_anchor",
        feature_available_at={"score": "2026-10-03T20:00:00Z"},
    )
    first = SimpleNamespace(**base, features={"score": 60})
    second = SimpleNamespace(**base, features={"score": 70})

    assert _decision_fingerprint(first) != _decision_fingerprint(second)
