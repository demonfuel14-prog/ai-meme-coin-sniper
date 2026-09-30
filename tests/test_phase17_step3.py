from python.phase17_security import (
    PHASE17_SECURITY_VERSION,
    SECURITY_HISTORY_LIMIT,
    SECURITY_HEADERS,
)


def test_phase17_security_contract():
    assert PHASE17_SECURITY_VERSION == "phase17_security_v1"
    assert SECURITY_HISTORY_LIMIT >= 100
    assert SECURITY_HEADERS["X-Content-Type-Options"] == "nosniff"
    assert SECURITY_HEADERS["X-Frame-Options"] == "DENY"