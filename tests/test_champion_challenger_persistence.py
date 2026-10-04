import json

from python import champion_challenger


def test_comparison_history_empty_or_corrupt_is_safe(tmp_path, monkeypatch):
    path = tmp_path / "comparison.json"
    monkeypatch.setattr(champion_challenger, "HISTORY_PATH", path)

    assert champion_challenger.load_comparison_history() == []

    path.write_text("", encoding="utf-8")
    assert champion_challenger.load_comparison_history() == []

    path.write_text("{broken", encoding="utf-8")
    assert champion_challenger.load_comparison_history() == []


def test_comparison_history_atomic_round_trip(tmp_path, monkeypatch):
    path = tmp_path / "comparison.json"
    monkeypatch.setattr(champion_challenger, "HISTORY_PATH", path)

    champion_challenger.save_comparison_observation({"id": 1})
    champion_challenger.save_comparison_observation({"id": 2})

    assert champion_challenger.load_comparison_history() == [{"id": 1}, {"id": 2}]
    assert json.loads(path.read_text(encoding="utf-8")) == [{"id": 1}, {"id": 2}]
    assert list(tmp_path.glob("comparison.json.*.tmp")) == []


def test_shadow_history_atomic_round_trip(tmp_path, monkeypatch):
    path = tmp_path / "shadow.json"
    monkeypatch.setattr(champion_challenger, "SHADOW_HISTORY_PATH", path)

    champion_challenger.save_shadow_result({"id": 1})
    champion_challenger.save_shadow_history([{"id": 2}])

    assert champion_challenger.load_shadow_history() == [{"id": 2}]
    assert json.loads(path.read_text(encoding="utf-8")) == [{"id": 2}]
