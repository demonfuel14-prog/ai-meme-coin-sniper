import requests

from python.phase16_monitoring import HealthchecksTransport


class Response:
    def __init__(self, status_code=200):
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))


def test_healthchecks_transport_uses_start_fail_and_never_returns_secret_url():
    calls = []

    def requester(url, **kwargs):
        calls.append((url, kwargs))
        return Response(200)

    transport = HealthchecksTransport(
        "https://hc-ping.com/secret-uuid?x=1",
        requester=requester,
        sleeper=lambda _: None,
    )
    start = transport.signal("start", {"event": "scan"})
    fail = transport.signal("fail", {"event": "failure"})
    log = transport.signal("log", {"event": "log"})
    success = transport.signal("success", {"event": "ok"})

    assert calls[0][0] == "https://hc-ping.com/secret-uuid/start?x=1"
    assert calls[1][0] == "https://hc-ping.com/secret-uuid/fail?x=1"
    assert calls[2][0] == "https://hc-ping.com/secret-uuid/log?x=1"
    assert calls[3][0] == "https://hc-ping.com/secret-uuid?x=1"
    assert start["ok"] and fail["ok"] and log["ok"] and success["ok"]
    assert "url" not in start
    assert "secret-uuid" not in repr(start)