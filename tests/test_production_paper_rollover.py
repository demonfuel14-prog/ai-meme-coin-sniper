import json
from pathlib import Path

import pytest

from python.production_paper_archive import (
    COORDINATED_EPOCH_FILES,
)
from python.production_paper_rollover import (
    FRESH_STARTING_BALANCE_USD,
    ProductionPaperRolloverError,
    ROLLOVER_STATUS_COMPLETED,
    execute_rollover,
    validate_rollover_request,
)


def _write_json(
    path: Path,
    value,
) -> None:
    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    path.write_text(
        json.dumps(
            value,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def _request() -> dict:
    return {
        "request_id": (
            "phase15_step8_fresh_epoch_v1"
        ),
        "action": (
            "fresh_production_paper_epoch"
        ),
        "target_environment": (
            "railway_production_paper"
        ),
        "simulation_only": True,
        "starting_balance_usd": 1000.0,
        "automatic_champion_promotion_allowed": False,
    }


def _seed_data(
    data_dir: Path,
) -> None:
    paper = {
        "starting_balance": 1000.0,
        "virtual_balance": 74.0,
        "open_positions": [],
        "closed_trades": [
            {
                "symbol": "OLD",
                "realized_pnl": -926.0,
            }
        ],
        "updated_at": (
            "2026-09-30T00:00:00+00:00"
        ),
    }

    active = {
        "test_id": (
            "challenger_test_old"
        ),
        "proposal_id": (
            "proposal_old"
        ),
        "status": "TESTING",
        "champion_version": (
            "strategy_14"
        ),
        "challenger_version": (
            "strategy_14_candidate"
        ),
        "automatic_promotion_allowed": False,
    }

    proposals = [
        {
            "proposal_id": (
                "proposal_old"
            ),
            "status": "TESTING",
            "champion_version": (
                "strategy_14"
            ),
            "proposed_challenger_version": (
                "strategy_14_candidate"
            ),
            "automatic_promotion_allowed": False,
        }
    ]

    payloads = {
        "paper_trade_history.json": (
            paper
        ),
        "simulated_execution_history.jsonl": (
            None
        ),
        "champion_challenger_history.json": [
            {"old": True}
        ],
        "champion_challenger_shadow_history.json": [
            {"old": True}
        ],
        "challenger_test_state.json": (
            active
        ),
        "strategy_proposal_history.json": (
            proposals
        ),
        "experiment_history.json": [
            {"historical": True}
        ],
        "daily_limit_state.json": {
            "old": True
        },
        "runtime_state.json": {
            "bot_status": "RUNNING"
        },
        "scanner_state.json": {
            "tokens": [
                {"old": True}
            ]
        },
    }

    assert set(payloads) == set(
        COORDINATED_EPOCH_FILES
    )

    for filename, payload in (
        payloads.items()
    ):
        path = (
            data_dir
            / filename
        )

        if filename.endswith(
            ".jsonl"
        ):
            path.write_text(
                '{"old": true}\n',
                encoding="utf-8",
            )

        else:
            _write_json(
                path,
                payload,
            )


def test_request_contract_accepts_fresh_simulation_epoch():
    validated = (
        validate_rollover_request(
            _request()
        )
    )

    assert (
        validated[
            "starting_balance_usd"
        ]
        == FRESH_STARTING_BALANCE_USD
    )

    assert (
        validated[
            "simulation_only"
        ]
        is True
    )

    assert (
        validated[
            "automatic_champion_promotion_allowed"
        ]
        is False
    )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        (
            "simulation_only",
            False,
        ),
        (
            "starting_balance_usd",
            999.0,
        ),
        (
            "starting_balance_usd",
            1001.0,
        ),
        (
            "automatic_champion_promotion_allowed",
            True,
        ),
        (
            "target_environment",
            "local",
        ),
        (
            "action",
            "unsupported_action",
        ),
    ],
)
def test_request_contract_fails_closed(
    field,
    value,
):
    request = _request()
    request[field] = value

    with pytest.raises(
        ProductionPaperRolloverError
    ):
        validate_rollover_request(
            request
        )


def test_full_rollover_archives_old_epoch_and_starts_clean_epoch(
    tmp_path,
):
    data_dir = (
        tmp_path
        / "data"
    )

    data_dir.mkdir()

    _seed_data(
        data_dir
    )

    old_experiments = (
        data_dir
        / "experiment_history.json"
    ).read_bytes()

    old_runtime = (
        data_dir
        / "runtime_state.json"
    ).read_bytes()

    old_scanner = (
        data_dir
        / "scanner_state.json"
    ).read_bytes()

    result = execute_rollover(
        data_dir=data_dir,
        request=_request(),
        code_revision="deadbeef",
        enforce_railway=False,
    )

    assert (
        result["status"]
        == ROLLOVER_STATUS_COMPLETED
    )

    assert (
        result["idempotent_replay"]
        is False
    )

    archive_dir = Path(
        result["archive_dir"]
    )

    assert archive_dir.exists()

    assert (
        archive_dir
        / "manifest.json"
    ).exists()

    assert (
        archive_dir
        / "manifest.sha256"
    ).exists()

    paper = json.loads(
        (
            data_dir
            / "paper_trade_history.json"
        ).read_text(
            encoding="utf-8"
        )
    )

    assert (
        paper["starting_balance"]
        == 1000.0
    )

    assert (
        paper["virtual_balance"]
        == 1000.0
    )

    assert (
        paper["open_positions"]
        == []
    )

    assert (
        paper["closed_trades"]
        == []
    )

    assert (
        data_dir
        / "simulated_execution_history.jsonl"
    ).read_bytes() == b""

    assert json.loads(
        (
            data_dir
            / "champion_challenger_history.json"
        ).read_text()
    ) == []

    assert json.loads(
        (
            data_dir
            / "champion_challenger_shadow_history.json"
        ).read_text()
    ) == []

    assert not (
        data_dir
        / "challenger_test_state.json"
    ).exists()

    assert (
        data_dir
        / "experiment_history.json"
    ).read_bytes() == old_experiments

    assert (
        data_dir
        / "runtime_state.json"
    ).read_bytes() == old_runtime

    assert (
        data_dir
        / "scanner_state.json"
    ).read_bytes() == old_scanner

    proposals = json.loads(
        (
            data_dir
            / "strategy_proposal_history.json"
        ).read_text()
    )

    assert (
        proposals[0]["status"]
        == "STALE_CHAMPION"
    )

    assert (
        proposals[0][
            "stale_reason"
        ]
        == "production_paper_epoch_rollover"
    )

    assert (
        proposals[0][
            "automatic_promotion_allowed"
        ]
        is False
    )

    lineage = json.loads(
        (
            data_dir
            / "production_paper_epoch.json"
        ).read_text()
    )

    assert (
        lineage["epoch_id"]
        == result["new_epoch_id"]
    )

    assert (
        lineage[
            "starting_balance_usd"
        ]
        == 1000.0
    )

    assert (
        lineage[
            "automatic_champion_promotion_allowed"
        ]
        is False
    )

    assert (
        result[
            "validation_run_id"
        ]
        == lineage[
            "validation_run_id"
        ]
    )


def test_rollover_is_idempotent_after_completion(
    tmp_path,
):
    data_dir = (
        tmp_path
        / "data"
    )

    data_dir.mkdir()

    _seed_data(
        data_dir
    )

    first = execute_rollover(
        data_dir=data_dir,
        request=_request(),
        code_revision="deadbeef",
        enforce_railway=False,
    )

    state = json.loads(
        (
            data_dir
            / "production_paper_rollover_state.json"
        ).read_text(
            encoding="utf-8"
        )
    )

    boundary = state[
        "initial_boundary"
    ]

    assert (
        boundary["starting_balance"]
        == 1000.0
    )

    assert (
        boundary["virtual_balance"]
        == 1000.0
    )

    assert (
        boundary["open_positions"]
        == 0
    )

    assert (
        boundary["closed_trades"]
        == 0
    )

    # Simulate normal forward-paper activity after
    # the rollover has already completed.
    paper_path = (
        data_dir
        / "paper_trade_history.json"
    )

    paper = json.loads(
        paper_path.read_text(
            encoding="utf-8"
        )
    )

    paper["virtual_balance"] = 975.0

    paper["closed_trades"] = [
        {
            "symbol": "NEW",
            "realized_pnl": -25.0,
        }
    ]

    paper_path.write_text(
        json.dumps(
            paper,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    (
        data_dir
        / "simulated_execution_history.jsonl"
    ).write_text(
        '{"new_epoch_execution": true}\n',
        encoding="utf-8",
    )

    evolved_paper = (
        paper_path.read_bytes()
    )

    second = execute_rollover(
        data_dir=data_dir,
        request=_request(),
        code_revision="deadbeef",
        enforce_railway=False,
    )

    assert (
        first["new_epoch_id"]
        == second["new_epoch_id"]
    )

    assert (
        second[
            "idempotent_replay"
        ]
        is True
    )

    assert (
        paper_path.read_bytes()
        == evolved_paper
    )

    assert (
        second[
            "initial_boundary"
        ]["starting_balance"]
        == 1000.0
    )

    assert (
        second[
            "initial_boundary"
        ]["closed_trades"]
        == 0
    )


def test_different_request_cannot_overwrite_completed_epoch(
    tmp_path,
):
    data_dir = (
        tmp_path
        / "data"
    )

    data_dir.mkdir()

    _seed_data(
        data_dir
    )

    execute_rollover(
        data_dir=data_dir,
        request=_request(),
        code_revision="deadbeef",
        enforce_railway=False,
    )

    other = _request()

    other["request_id"] = (
        "different_request"
    )

    with pytest.raises(
        ProductionPaperRolloverError
    ):
        execute_rollover(
            data_dir=data_dir,
            request=other,
            code_revision="deadbeef",
            enforce_railway=False,
        )


def test_archive_preserves_pre_rollover_challenger_state(
    tmp_path,
):
    data_dir = (
        tmp_path
        / "data"
    )

    data_dir.mkdir()

    _seed_data(
        data_dir
    )

    result = execute_rollover(
        data_dir=data_dir,
        request=_request(),
        code_revision="deadbeef",
        enforce_railway=False,
    )

    archive_dir = Path(
        result["archive_dir"]
    )

    archived_state = list(
        archive_dir.rglob(
            "challenger_test_state.json"
        )
    )

    assert (
        len(archived_state)
        == 1
    )

    archived = json.loads(
        archived_state[0].read_text()
    )

    assert (
        archived["test_id"]
        == "challenger_test_old"
    )

    assert (
        archived["status"]
        == "TESTING"
    )


def test_local_account_is_not_valid_production_target(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setenv(
        "RAILWAY_ENVIRONMENT_NAME",
        "production",
    )

    monkeypatch.setenv(
        "RAILWAY_SERVICE_NAME",
        "ai-meme-coin-sniper",
    )

    monkeypatch.setenv(
        "RAILWAY_VOLUME_MOUNT_PATH",
        "/data",
    )

    data_dir = (
        tmp_path
        / "python"
    )

    data_dir.mkdir()

    _seed_data(
        data_dir
    )

    with pytest.raises(
        ProductionPaperRolloverError
    ):
        execute_rollover(
            data_dir=data_dir,
            request=_request(),
            code_revision="deadbeef",
            enforce_railway=True,
        )


def test_run_bot_executes_rollover_before_dashboard_and_scanner():
    source = Path(
        "run_bot.py"
    ).read_text(
        encoding="utf-8"
    )

    assert (
        "from python.production_paper_rollover import ("
        in source
    )

    call = (
        "rollover_result = "
        "perform_startup_rollover_if_requested("
    )

    assert call in source

    assert (
        source.index(call)
        < source.index(
            "from dashboard import app"
        )
    )

    assert (
        source.index(call)
        < source.index(
            "send_discord_alert("
        )
    )

    assert (
        source.index(call)
        < source.index(
            "scanner_thread.start()"
        )
    )

    assert (
        'os.environ["VALIDATION_RUN_ID"] = validation_run_id'
        in source
    )



def test_rollover_json_loader_accepts_utf8_bom(
    tmp_path,
):
    from python.production_paper_rollover import (
        _load_json,
    )

    path = (
        tmp_path
        / "bom_request.json"
    )

    path.write_bytes(
        b"\xef\xbb\xbf"
        + b'{"simulation_only": true}'
    )

    loaded = _load_json(
        path
    )

    assert loaded == {
        "simulation_only": True
    }
