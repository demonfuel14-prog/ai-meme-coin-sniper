import json
import math

import python.foundry_live_research as live_research
from python.foundry_live_research import _atomic_write, _bound_runtime_state


def test_runtime_state_is_permanently_bounded(monkeypatch):
    monkeypatch.setenv("FOUNDRY_MAX_RUNTIME_OPPORTUNITIES", "120")
    state = {
        "opportunities": {
            f"o{i:03d}": {"observed_at": f"2026-01-01T00:{i % 60:02d}:00+00:00"}
            for i in range(200)
        },
        "candidates": {
            "candidate": {
                "outcomes": {
                    f"o{i:03d}": {
                        "timestamp": f"2026-01-01T00:{i % 60:02d}:00+00:00",
                        "scope": "training",
                    }
                    for i in range(200)
                },
                "training_opportunity_ids": [f"o{i:03d}" for i in range(200)],
                "forward_opportunity_ids": [],
                "opportunity_fingerprints": {
                    f"o{i:03d}": f"fp{i:03d}" for i in range(200)
                },
            }
        },
    }

    telemetry = _bound_runtime_state(state)

    assert telemetry["runtime_limit"] == 120
    assert len(state["opportunities"]) <= 120
    candidate = state["candidates"]["candidate"]
    assert len(candidate["outcomes"]) <= 120
    assert len(candidate["training_opportunity_ids"]) <= 120
    assert len(candidate["opportunity_fingerprints"]) <= 120


def test_runtime_bound_rejects_unsafe_tiny_window(monkeypatch):
    monkeypatch.setenv("FOUNDRY_MAX_RUNTIME_OPPORTUNITIES", "60")
    try:
        _bound_runtime_state({"opportunities": {}, "candidates": {}})
    except ValueError as exc:
        assert "must be >= 120" in str(exc)
    else:
        raise AssertionError("unsafe tiny runtime window was accepted")


def test_atomic_write_streams_without_whole_tree_safe_value_copy(tmp_path, monkeypatch):
    def fail_if_called(_value):
        raise AssertionError("_atomic_write must not clone the full state with _safe_value")

    monkeypatch.setattr(live_research, "_safe_value", fail_if_called)

    payload = {
        "finite": 1.25,
        "nan": float("nan"),
        "positive_inf": float("inf"),
        "negative_inf": float("-inf"),
        "nested": {
            "rows": [
                {"value": 3.5},
                {"value": float("nan")},
            ],
        },
    }
    path = tmp_path / "foundry_state.json"

    _atomic_write(path, payload)

    loaded = json.loads(path.read_text(encoding="utf-8"))
    assert loaded["finite"] == 1.25
    assert loaded["nan"] is None
    assert loaded["positive_inf"] == 999999.0
    assert loaded["negative_inf"] == -999999.0
    assert loaded["nested"]["rows"][0]["value"] == 3.5
    assert loaded["nested"]["rows"][1]["value"] is None


def test_streamed_atomic_write_matches_safe_value_semantics(tmp_path):
    payload = {
        "z": (1, 2, float("inf")),
        "a": {"x": float("nan"), "y": -float("inf")},
    }
    expected = live_research._safe_value(payload)
    path = tmp_path / "state.json"

    _atomic_write(path, payload)

    assert json.loads(path.read_text(encoding="utf-8")) == expected
