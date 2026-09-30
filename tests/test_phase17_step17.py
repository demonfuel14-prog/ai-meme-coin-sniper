from python.phase17_security import (
    scan_persistent_secret_exposure,
    validate_production_environment,
)


def test_failure_injection_detects_debug_mode():
    heartbeat = (
        "https"
        + "://monitor.invalid/"
        + "secret-value-123456789"
    )

    report = validate_production_environment(
        {
            "RAILWAY_ENVIRONMENT_NAME": "production",
            "RAILWAY_GIT_BRANCH": "main",
            "HEARTBEAT_URL": heartbeat,
            "FLASK_DEBUG": "true",
        }
    )

    assert report["secure"] is False


def test_failure_injection_detects_persisted_secret(tmp_path):
    data = tmp_path / "data"
    data.mkdir()

    secret = "failure-injection-secret-123456789"

    (data / "leak.json").write_text(
        '{"leak": "' + secret + '"}',
        encoding="utf-8",
    )

    report = scan_persistent_secret_exposure(
        data,
        environ={"API_TOKEN": secret},
    )

    assert report["secure"] is False
    assert len(report["matches"]) == 1
    assert secret not in repr(report)