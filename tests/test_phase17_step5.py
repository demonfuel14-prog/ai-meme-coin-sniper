from python.phase17_security import sanitize_value


def test_recursive_secret_safe_serialization():
    secret = "abcdefghijklmnop123456"
    env = {"API_TOKEN": secret}

    source = {
        "safe": "yes",
        "api_token": secret,
        "nested": {
            "message": f"failure {secret}",
            "password": "another-secret",
        },
    }

    result = sanitize_value(
        source,
        environ=env,
    )

    assert result["safe"] == "yes"
    assert result["api_token"] == "[REDACTED]"
    assert secret not in result["nested"]["message"]
    assert result["nested"]["password"] == "[REDACTED]"