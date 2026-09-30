import os

from python.phase17_security import (
    CRITICAL_STATE_FILES,
    audit_critical_files,
)


def test_critical_state_file_security_audit(tmp_path):
    data = tmp_path / "data"
    data.mkdir()

    for name in CRITICAL_STATE_FILES:
        (data / name).write_text(
            "{}",
            encoding="utf-8",
        )

    report = audit_critical_files(
        data
    )

    assert report["secure"] is True
    assert len(report["files"]) == len(
        CRITICAL_STATE_FILES
    )

    assert all(
        item["status"] == "ok"
        for item in report["files"]
    )


def test_missing_critical_state_file_is_not_secure(
    tmp_path,
):
    data = tmp_path / "data"
    data.mkdir()

    report = audit_critical_files(
        data
    )

    assert report["secure"] is False

    assert any(
        item["status"] == "missing"
        for item in report["files"]
    )


def test_posix_world_writable_file_is_rejected_when_supported(
    tmp_path,
):
    # Windows uses NTFS ACLs rather than POSIX world-write
    # permission semantics. Railway/Linux still receives the
    # real S_IWOTH security check.
    if os.name == "nt":
        return

    data = tmp_path / "data"
    data.mkdir()

    for name in CRITICAL_STATE_FILES:
        path = data / name

        path.write_text(
            "{}",
            encoding="utf-8",
        )

        path.chmod(
            0o644
        )

    target = (
        data
        / CRITICAL_STATE_FILES[0]
    )

    target.chmod(
        0o666
    )

    report = audit_critical_files(
        data
    )

    assert report["secure"] is False

    assert any(
        item["file"]
        == CRITICAL_STATE_FILES[0]
        and item["status"]
        == "world_writable"
        for item in report["files"]
    )