from python.phase16_monitoring import NotificationRouter, build_incident


class FakeTransport:
    configured = True

    def __init__(self):
        self.signals = []

    def signal(self, signal, payload=None):
        self.signals.append(signal)
        return {"configured": True, "ok": True, "signal": signal}


def test_notification_router_logs_internal_incidents_without_marking_liveness_down():
    transport = FakeTransport()
    discord = []
    router = NotificationRouter(transport, discord.append)
    incident = build_incident(
        kind="storage_integrity",
        key="production_storage",
        severity="critical",
        message="storage bad",
    )
    opened = router.opened(incident, {"event": "open"})
    recovered = router.recovered(incident, {"event": "recovered"})
    assert opened["discord_sent"]
    assert recovered["discord_sent"]
    assert transport.signals == ["log", "log"]
    assert "storage_integrity" in discord[0]
    assert "RECOVERED" in discord[1]