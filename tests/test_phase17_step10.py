from python.phase17_security import safe_error_summary


def test_error_diagnostics_do_not_leak_environment_secret():
    secret = "secret-token-value-123456789"

    error = RuntimeError(
        f"request failed with {secret}"
    )

    result = safe_error_summary(
        error,
        environ={"API_TOKEN": secret},
    )

    assert result["error_type"] == "RuntimeError"
    assert secret not in result["error"]
    assert "[REDACTED]" in result["error"]