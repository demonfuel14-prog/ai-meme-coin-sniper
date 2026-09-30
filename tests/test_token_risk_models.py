from python.token_risk_models import RiskFinding, TokenRiskAssessment


def test_models_are_immutable():
    finding = RiskFinding(
        code="TEST",
        severity="WARN",
        score=10,
        observed_value=1,
        threshold=2,
        description="test",
    )

    assessment = TokenRiskAssessment(
        timestamp="2026-01-01T00:00:00Z",
        address="token",
        symbol="TOK",
        risk_score=10,
        classification="WARN",
        allowed=True,
        findings=(finding,),
        unavailable_checks=("holder_concentration",),
    )

    assert assessment.findings == (finding,)
    assert assessment.allowed is True
