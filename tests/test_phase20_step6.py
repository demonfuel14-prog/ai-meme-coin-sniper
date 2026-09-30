from python.phase20_safety_review import review_environment_names


def test_environment_review_never_requires_secret_values():
    safe = review_environment_names(["HEARTBEAT_URL", "DISCORD_WEBHOOK_URL", "PORT"])
    assert safe["secure"] is True
    assert safe["values_inspected"] is False
    flagged = review_environment_names(["PORT", "WALLET_SECRET_KEY"])
    assert flagged["secure"] is False
    assert flagged["flagged_names"] == ("WALLET_SECRET_KEY",)
    assert flagged["values_inspected"] is False