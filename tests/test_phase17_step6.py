import pytest

from python.phase17_security import (
    validate_outbound_url,
    validate_production_environment,
)


def test_production_environment_requires_secure_heartbeat():
    secure = "https" + "://monitor.invalid/abc123456789"

    report = validate_production_environment(
        {
            "RAILWAY_ENVIRONMENT_NAME": "production",
            "RAILWAY_GIT_BRANCH": "main",
            "HEARTBEAT_URL": secure,
        }
    )

    assert report["secure"] is True
    assert report["heartbeat_configured"] is True
    assert report["heartbeat_https"] is True


def test_insecure_outbound_url_is_rejected():
    insecure = "http" + "://monitor.invalid/abc"

    with pytest.raises(ValueError):
        validate_outbound_url(
            "HEARTBEAT_URL",
            insecure,
            required=True,
        )


def test_debug_mode_degrades_production_security():
    secure = "https" + "://monitor.invalid/abc123456789"

    report = validate_production_environment(
        {
            "RAILWAY_ENVIRONMENT_NAME": "production",
            "RAILWAY_GIT_BRANCH": "main",
            "HEARTBEAT_URL": secure,
            "FLASK_DEBUG": "1",
        }
    )

    assert report["secure"] is False
    assert "FLASK_DEBUG_enabled" in report["issues"]