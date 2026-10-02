import json

from python import foundry_fair_start_reset as reset


def _redirect(tmp_path, monkeypatch):
    monkeypatch.setattr(reset, "data_path", lambda name: tmp_path / name)
    monkeypatch.setattr(reset, "RESET_MARKER", tmp_path / "foundry_fair_start_reset.json")


def test_fair_start_reset_backs_up_research_and_preserves_protected(tmp_path, monkeypatch):
    _redirect(tmp_path, monkeypatch)
    monkeypatch.setenv("FOUNDRY_FAIR_START_RESET_TOKEN", "fair-60-v1")
    for name in reset.RESET_FILES:
        (tmp_path / name).write_text('{"old": true}', encoding="utf-8")
    for name in reset.PROTECTED_FILES:
        (tmp_path / name).write_text('{"protected": true}', encoding="utf-8")

    result = reset.maybe_run_foundry_fair_start_reset()

    assert result["status"] == "complete"
    assert set(result["reset_files"]) == set(reset.RESET_FILES)
    assert all(not (tmp_path / name).exists() for name in reset.RESET_FILES)
    assert all((tmp_path / name).read_text() == '{"protected": true}' for name in reset.PROTECTED_FILES)
    backup = tmp_path / "backups" / result["backup_dir"].split("/")[-1]
    assert all((backup / name).exists() for name in reset.RESET_FILES)


def test_fair_start_reset_is_one_shot_for_same_token(tmp_path, monkeypatch):
    _redirect(tmp_path, monkeypatch)
    monkeypatch.setenv("FOUNDRY_FAIR_START_RESET_TOKEN", "fair-60-v1")
    first = reset.maybe_run_foundry_fair_start_reset()
    second = reset.maybe_run_foundry_fair_start_reset()
    assert first["status"] == "complete"
    assert second["status"] == "already_complete"
