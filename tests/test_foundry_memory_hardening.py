from python.foundry_live_research import _bound_runtime_state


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
