from python.phase17_security import (
    scan_persistent_secret_exposure,
)


def test_persistent_secret_exposure_is_detected_without_returning_secret(tmp_path):
    data = tmp_path / "data"
    data.mkdir()

    secret = "super-secret-value-123456789"

    (data / "state.json").write_text(
        '{"value": "' + secret + '"}',
        encoding="utf-8",
    )

    report = scan_persistent_secret_exposure(
        data,
        environ={"API_TOKEN": secret},
    )

    assert report["secure"] is False
    assert report["matches"]
    assert secret not in repr(report)
    assert "secret_fingerprint" in report["matches"][0]


def test_clean_persistent_state_passes_secret_scan(tmp_path):
    data = tmp_path / "data"
    data.mkdir()

    secret = "super-secret-value-123456789"

    (data / "state.json").write_text(
        '{"value": "safe"}',
        encoding="utf-8",
    )

    report = scan_persistent_secret_exposure(
        data,
        environ={"API_TOKEN": secret},
    )

    assert report["secure"] is True
    assert report["matches"] == []