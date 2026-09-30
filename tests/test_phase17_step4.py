from python.phase17_security import redact_text


def test_secret_values_are_redacted_from_text():
    secret = "https" + "://monitor.invalid/very-secret-value-123456"
    env = {"HEARTBEAT_URL": secret}

    result = redact_text(
        f"failed while using {secret}",
        environ=env,
    )

    assert secret not in result
    assert "[REDACTED]" in result


def test_bearer_tokens_are_redacted():
    result = redact_text(
        "Authorization: Bearer abcdefghijklmnopqrstuvwxyz"
    )

    assert "abcdefghijklmnopqrstuvwxyz" not in result
    assert "[REDACTED]" in result