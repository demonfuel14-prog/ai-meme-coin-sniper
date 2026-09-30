from python.phase17_security import (
    SECURITY_HEADERS,
    apply_security_headers,
)


class Response:
    def __init__(self):
        self.headers = {}


def test_phase17_security_headers_are_applied():
    response = apply_security_headers(
        Response()
    )

    for name, value in SECURITY_HEADERS.items():
        assert response.headers[name] == value

    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Cache-Control"].startswith("no-store")