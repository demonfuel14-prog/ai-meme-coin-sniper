import json
import os
import time

import pytest

from python.production_preflight import (
    ProductionPreflightError,
    run_production_preflight,
)
from python.production_state_quarantine import (
    find_stale_artifacts,
    quarantine_and_relocate_stale_artifact,
    sha256_file,
)


def seed_production_state(data_dir):
    data_dir.mkdir()

    (data_dir / "paper_trade_history.json").write_text(
        json.dumps(
            {
                "starting_balance": 1000.0,
                "virtual_balance": 900.0,
                "open_positions": [],
                "closed_trades": [],
            }
        ),
        encoding="utf-8",
    )

    (data_dir / "production_paper_epoch.json").write_text(
        json.dumps(
            {
                "epoch_id": "e1",
                "mode": "simulation_only",
                "starting_balance_usd": 1000.0,
                "automatic_champion_promotion_allowed": False,
                "validation_run_id": "v1",
            }
        ),
        encoding="utf-8",
    )

    (data_dir / "production_paper_rollover_state.json").write_text(
        json.dumps(
            {
                "status": "COMPLETED",
                "new_epoch_id": "e1",
            }
        ),
        encoding="utf-8",
    )


def production_env():
    return {
        "RAILWAY_ENVIRONMENT_NAME": "production",
        "RAILWAY_VOLUME_MOUNT_PATH": "/data",
    }


def make_stale(path):
    path.write_text(
        "orphaned-temp-state",
        encoding="utf-8",
    )

    old = time.time() - 3600.0
    os.utime(path, (old, old))


def test_stale_artifact_is_copied_verified_and_relocated(tmp_path):
    data_dir = tmp_path / "data"
    data_dir.mkdir()

    stale = data_dir / "state.json.tmp"
    make_stale(stale)

    original_hash = sha256_file(stale)

    quarantine = quarantine_and_relocate_stale_artifact(
        stale,
        reason="test stale artifact",
        quarantine_root=(
            data_dir
            / "backups"
            / "production_state_quarantine"
        ),
    )

    assert not stale.exists()

    copied = quarantine / "state.json.tmp"
    relocated = quarantine / "relocated_source_state.json.tmp"

    assert copied.is_file()
    assert relocated.is_file()

    assert sha256_file(copied) == original_hash
    assert sha256_file(relocated) == original_hash

    manifest = json.loads(
        (quarantine / "manifest.json").read_text(
            encoding="utf-8"
        )
    )

    assert manifest["source_preserved"] is True
    assert manifest["source_relocated"] is True
    assert manifest["relocated_sha256"] == original_hash


def test_preflight_recovers_stale_artifact_without_startup_loop(
    tmp_path,
):
    data_dir = tmp_path / "data"
    seed_production_state(data_dir)

    stale = data_dir / "scanner_state.json.tmp"
    make_stale(stale)

    first = run_production_preflight(
        data_dir=data_dir,
        environ=production_env(),
        enforce_railway_path=False,
    )

    assert first["passed"] is True
    assert first["simulation_only"] is True
    assert (
        first["automatic_champion_promotion_allowed"]
        is False
    )

    assert not stale.exists()
    assert find_stale_artifacts(data_dir) == []

    relocated = list(
        (
            data_dir
            / "backups"
            / "production_state_quarantine"
        ).rglob(
            "relocated_source_scanner_state.json.tmp"
        )
    )

    assert len(relocated) == 1

    # Critical regression:
    # the next startup must also pass rather than detecting
    # the exact same stale root artifact again.
    second = run_production_preflight(
        data_dir=data_dir,
        environ=production_env(),
        enforce_railway_path=False,
    )

    assert second["passed"] is True
    assert find_stale_artifacts(data_dir) == []


def test_recent_temp_artifact_is_not_relocated(tmp_path):
    data_dir = tmp_path / "data"
    seed_production_state(data_dir)

    recent = data_dir / "active_write.json.tmp"

    recent.write_text(
        "active-temp-state",
        encoding="utf-8",
    )

    result = run_production_preflight(
        data_dir=data_dir,
        environ=production_env(),
        enforce_railway_path=False,
    )

    assert result["passed"] is True
    assert recent.is_file()


def test_quarantine_disabled_remains_fail_closed(tmp_path):
    data_dir = tmp_path / "data"
    seed_production_state(data_dir)

    stale = data_dir / "state.json.pending"
    make_stale(stale)

    with pytest.raises(
        ProductionPreflightError,
        match="Stale production temp artifacts detected",
    ):
        run_production_preflight(
            data_dir=data_dir,
            environ=production_env(),
            quarantine_on_error=False,
            enforce_railway_path=False,
        )

    assert stale.is_file()
