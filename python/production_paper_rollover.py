from __future__ import annotations

import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from python.production_paper_archive import (
    COORDINATED_EPOCH_FILES,
    PRODUCTION_PAPER_ARCHIVE_DIRECTORY,
    archive_production_epoch,
    verify_epoch_archive,
)
from python.production_paper_epoch_lineage import generate_epoch_id
from python.production_paper_fresh_epoch import (
    BUNDLE_MANIFEST_FILENAME,
    EPOCH_LINEAGE_FILENAME,
    STAGED_REPLACEMENT_FILES,
    build_fresh_epoch_bundle,
    verify_fresh_epoch_bundle,
)

ROLLOVER_ENGINE_VERSION = "production_paper_rollover_v1"
ROLLOVER_REQUEST_ACTION = "fresh_production_paper_epoch"
ROLLOVER_STATE_FILENAME = "production_paper_rollover_state.json"
ROLLOVER_STAGING_DIRECTORY = "backups/production_paper_rollover_staging"

ROLLOVER_STATUS_INTENT = "INTENT"
ROLLOVER_STATUS_PREPARED = "PREPARED"
ROLLOVER_STATUS_APPLYING = "APPLYING"
ROLLOVER_STATUS_COMPLETED = "COMPLETED"

FRESH_STARTING_BALANCE_USD = 1000.0


class ProductionPaperRolloverError(RuntimeError):
    pass


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _atomic_write_json(
    path: Path,
    payload: Any,
) -> None:
    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary = path.with_name(
        f".{path.name}.tmp"
    )

    with temporary.open(
        "w",
        encoding="utf-8",
    ) as handle:
        json.dump(
            payload,
            handle,
            indent=2,
            sort_keys=True,
        )
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())

    os.replace(
        temporary,
        path,
    )


def _load_json(
    path: Path,
    default: Any = None,
) -> Any:
    if not path.exists():
        return default

    try:
        # utf-8-sig accepts normal UTF-8 and safely strips
        # a UTF-8 BOM if an external editor or Windows tool
        # wrote one.
        with path.open(
            "r",
            encoding="utf-8-sig",
        ) as handle:
            return json.load(handle)

    except (
        OSError,
        json.JSONDecodeError,
    ) as exc:
        raise ProductionPaperRolloverError(
            f"Could not load rollover JSON: {path}"
        ) from exc


def _find_unique(
    root: Path,
    filename: str,
) -> Path:
    matches = [
        path
        for path in root.rglob(filename)
        if path.is_file()
    ]

    if len(matches) != 1:
        raise ProductionPaperRolloverError(
            f"Expected exactly one {filename!r} "
            f"under {root}; found {len(matches)}."
        )

    return matches[0]


def _find_existing_bundle(
    staging_root: Path,
    epoch_id: str,
) -> Path | None:
    if not staging_root.exists():
        return None

    matches: list[Path] = []

    for manifest in staging_root.rglob(
        BUNDLE_MANIFEST_FILENAME
    ):
        bundle_dir = manifest.parent

        try:
            verify_fresh_epoch_bundle(
                bundle_dir
            )

            lineage_path = _find_unique(
                bundle_dir,
                EPOCH_LINEAGE_FILENAME,
            )

            lineage = _load_json(
                lineage_path,
                {},
            )

        except Exception:
            continue

        if lineage.get("epoch_id") == epoch_id:
            matches.append(
                bundle_dir
            )

    if len(matches) > 1:
        raise ProductionPaperRolloverError(
            "More than one verified fresh bundle "
            "exists for this epoch."
        )

    return (
        matches[0]
        if matches
        else None
    )


def _copy_atomic(
    source: Path,
    target: Path,
) -> None:
    target.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary = target.with_name(
        f".{target.name}.rollover.tmp"
    )

    with source.open("rb") as src:
        with temporary.open("wb") as dst:
            shutil.copyfileobj(
                src,
                dst,
            )
            dst.flush()
            os.fsync(dst.fileno())

    os.replace(
        temporary,
        target,
    )


def validate_rollover_request(
    request: Any,
) -> dict[str, Any]:
    if not isinstance(
        request,
        dict,
    ):
        raise ProductionPaperRolloverError(
            "Rollover request must be an object."
        )

    required = {
        "request_id",
        "action",
        "target_environment",
        "simulation_only",
        "starting_balance_usd",
        "automatic_champion_promotion_allowed",
    }

    missing = sorted(
        required - set(request)
    )

    if missing:
        raise ProductionPaperRolloverError(
            "Rollover request is missing fields: "
            + ", ".join(missing)
        )

    request_id = str(
        request["request_id"]
    ).strip()

    allowed = (
        "abcdefghijklmnopqrstuvwxyz"
        "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        "0123456789_-"
    )

    if (
        not request_id
        or any(
            character not in allowed
            for character in request_id
        )
    ):
        raise ProductionPaperRolloverError(
            "Rollover request_id is invalid."
        )

    if (
        request["action"]
        != ROLLOVER_REQUEST_ACTION
    ):
        raise ProductionPaperRolloverError(
            "Unsupported rollover action."
        )

    if (
        request["target_environment"]
        != "railway_production_paper"
    ):
        raise ProductionPaperRolloverError(
            "Wrong rollover target environment."
        )

    if request["simulation_only"] is not True:
        raise ProductionPaperRolloverError(
            "Rollover must remain simulation-only."
        )

    if (
        float(
            request["starting_balance_usd"]
        )
        != FRESH_STARTING_BALANCE_USD
    ):
        raise ProductionPaperRolloverError(
            "Fresh paper balance must be "
            "exactly $1,000."
        )

    if (
        request[
            "automatic_champion_promotion_allowed"
        ]
        is not False
    ):
        raise ProductionPaperRolloverError(
            "Automatic Champion promotion "
            "must remain disabled."
        )

    return dict(request)


def _railway_guard(
    data_dir: Path,
) -> None:
    if (
        data_dir.resolve()
        != Path("/data")
    ):
        raise ProductionPaperRolloverError(
            "Production rollover is restricted "
            "to /data."
        )

    if (
        os.environ.get(
            "RAILWAY_ENVIRONMENT_NAME"
        )
        != "production"
    ):
        raise ProductionPaperRolloverError(
            "Railway production environment "
            "was not verified."
        )

    if (
        os.environ.get(
            "RAILWAY_SERVICE_NAME"
        )
        != "ai-meme-coin-sniper"
    ):
        raise ProductionPaperRolloverError(
            "Railway service identity "
            "was not verified."
        )

    if (
        os.environ.get(
            "RAILWAY_VOLUME_MOUNT_PATH"
        )
        != "/data"
    ):
        raise ProductionPaperRolloverError(
            "Railway volume mount "
            "was not verified."
        )


def _mark_active_proposal_stale(
    data_dir: Path,
    state: dict[str, Any],
    *,
    epoch_id: str,
    stale_at: str,
) -> bool:
    proposal_id = state.get(
        "proposal_id"
    )

    if not proposal_id:
        return False

    path = (
        data_dir
        / "strategy_proposal_history.json"
    )

    history = _load_json(
        path,
        [],
    )

    if not isinstance(
        history,
        list,
    ):
        raise ProductionPaperRolloverError(
            "Proposal history is not a list."
        )

    matches = [
        item
        for item in history
        if isinstance(item, dict)
        and item.get("proposal_id")
        == proposal_id
    ]

    if len(matches) != 1:
        raise ProductionPaperRolloverError(
            "Active Challenger proposal did not "
            "match exactly one proposal-history "
            "record."
        )

    proposal = matches[0]

    state_status = state.get(
        "status"
    )

    proposal_status = proposal.get(
        "status"
    )

    if state_status in {
        "TESTING",
        "DRAINING",
        "EVALUATION_READY",
    }:
        if proposal_status != "TESTING":
            raise ProductionPaperRolloverError(
                "Active Challenger proposal has "
                f"unexpected status "
                f"{proposal_status!r}."
            )

        proposal["status"] = (
            "STALE_CHAMPION"
        )

        proposal["stale_reason"] = (
            "production_paper_epoch_rollover"
        )

        proposal["stale_at"] = (
            stale_at
        )

        proposal["rollover_epoch_id"] = (
            epoch_id
        )

        proposal[
            "automatic_promotion_allowed"
        ] = False

        _atomic_write_json(
            path,
            history,
        )

        return True

    return False


def _restore_from_archive(
    data_dir: Path,
    archive_dir: Path,
) -> None:
    verify_epoch_archive(
        archive_dir
    )

    for filename in COORDINATED_EPOCH_FILES:
        source = _find_unique(
            archive_dir,
            filename,
        )

        _copy_atomic(
            source,
            data_dir / filename,
        )

    lineage_path = (
        data_dir
        / EPOCH_LINEAGE_FILENAME
    )

    if lineage_path.exists():
        lineage_path.unlink()


def _verify_fresh_active_state(
    data_dir: Path,
    epoch_id: str,
) -> dict[str, Any]:
    paper = _load_json(
        data_dir
        / "paper_trade_history.json",
        {},
    )

    if (
        float(
            paper.get(
                "starting_balance",
                -1,
            )
        )
        != FRESH_STARTING_BALANCE_USD
    ):
        raise ProductionPaperRolloverError(
            "Fresh starting balance "
            "verification failed."
        )

    if (
        float(
            paper.get(
                "virtual_balance",
                -1,
            )
        )
        != FRESH_STARTING_BALANCE_USD
    ):
        raise ProductionPaperRolloverError(
            "Fresh virtual balance "
            "verification failed."
        )

    if (
        paper.get("open_positions")
        != []
    ):
        raise ProductionPaperRolloverError(
            "Fresh paper account has "
            "open positions."
        )

    if (
        paper.get("closed_trades")
        != []
    ):
        raise ProductionPaperRolloverError(
            "Fresh paper account has "
            "historical closed trades."
        )

    execution_path = (
        data_dir
        / "simulated_execution_history.jsonl"
    )

    if execution_path.read_bytes() != b"":
        raise ProductionPaperRolloverError(
            "Execution history did not "
            "start fresh."
        )

    comparison = _load_json(
        data_dir
        / "champion_challenger_history.json",
    )

    if comparison != []:
        raise ProductionPaperRolloverError(
            "Champion/Challenger history "
            "did not start fresh."
        )

    shadow = _load_json(
        data_dir
        / "champion_challenger_shadow_history.json",
    )

    if shadow != []:
        raise ProductionPaperRolloverError(
            "Shadow history did not "
            "start fresh."
        )

    lineage = _load_json(
        data_dir
        / EPOCH_LINEAGE_FILENAME,
        {},
    )

    if (
        lineage.get("epoch_id")
        != epoch_id
    ):
        raise ProductionPaperRolloverError(
            "Active epoch lineage does not "
            "match the rollover."
        )

    if (
        lineage.get(
            "automatic_champion_promotion_allowed"
        )
        is not False
    ):
        raise ProductionPaperRolloverError(
            "Automatic Champion promotion "
            "is not disabled."
        )

    if (
        data_dir
        / "challenger_test_state.json"
    ).exists():
        raise ProductionPaperRolloverError(
            "Old active Challenger state "
            "was not retired."
        )

    return {
        "starting_balance": float(
            paper["starting_balance"]
        ),
        "virtual_balance": float(
            paper["virtual_balance"]
        ),
        "open_positions": 0,
        "closed_trades": 0,
        "execution_history_bytes": 0,
        "comparison_records": 0,
        "shadow_records": 0,
        "epoch_id": epoch_id,
        "automatic_champion_promotion_allowed": False,
    }


def execute_rollover(
    *,
    data_dir: Path,
    request: dict[str, Any],
    code_revision: str,
    enforce_railway: bool = True,
) -> dict[str, Any]:
    request = validate_rollover_request(
        request
    )

    data_dir = Path(
        data_dir
    )

    if enforce_railway:
        _railway_guard(
            data_dir
        )

    state_path = (
        data_dir
        / ROLLOVER_STATE_FILENAME
    )

    state = _load_json(
        state_path,
        None,
    )

    if (
        isinstance(state, dict)
        and state.get("status")
        == ROLLOVER_STATUS_COMPLETED
    ):
        if (
            state.get("request_id")
            != request["request_id"]
        ):
            raise ProductionPaperRolloverError(
                "A different production-paper "
                "rollover has already completed."
            )

        lineage = _load_json(
            data_dir
            / EPOCH_LINEAGE_FILENAME,
            {},
        )

        if (
            lineage.get("epoch_id")
            != state.get("new_epoch_id")
        ):
            raise ProductionPaperRolloverError(
                "Completed rollover epoch "
                "lineage does not match."
            )

        if (
            lineage.get(
                "automatic_champion_promotion_allowed"
            )
            is not False
        ):
            raise ProductionPaperRolloverError(
                "Completed epoch no longer "
                "preserves the manual Champion gate."
            )

        initial_boundary = state.get(
            "initial_boundary"
        )

        if not isinstance(
            initial_boundary,
            dict,
        ):
            raise ProductionPaperRolloverError(
                "Completed rollover is missing "
                "its verified initial boundary."
            )

        if (
            float(
                initial_boundary.get(
                    "starting_balance",
                    -1,
                )
            )
            != FRESH_STARTING_BALANCE_USD
        ):
            raise ProductionPaperRolloverError(
                "Completed rollover boundary "
                "has the wrong starting balance."
            )

        if (
            int(
                initial_boundary.get(
                    "open_positions",
                    -1,
                )
            )
            != 0
        ):
            raise ProductionPaperRolloverError(
                "Completed rollover boundary "
                "did not start with zero positions."
            )

        if (
            int(
                initial_boundary.get(
                    "closed_trades",
                    -1,
                )
            )
            != 0
        ):
            raise ProductionPaperRolloverError(
                "Completed rollover boundary "
                "did not start with zero trades."
            )

        return {
            "status": (
                ROLLOVER_STATUS_COMPLETED
            ),
            "idempotent_replay": True,
            "request_id": (
                request["request_id"]
            ),
            "new_epoch_id": (
                state["new_epoch_id"]
            ),
            "validation_run_id": (
                lineage.get(
                    "validation_run_id"
                )
            ),
            "archive_dir": (
                state["archive_dir"]
            ),
            "initial_boundary": (
                initial_boundary
            ),
        }

    if state is None:
        created_dt = datetime.now(
            timezone.utc
        )

        created_at = (
            created_dt.isoformat()
        )

        new_epoch_id = (
            generate_epoch_id(
                created_at=created_dt
            )
        )

        predecessor_epoch_id = (
            f"predecessor_{new_epoch_id}"
        )

        state = {
            "rollover_engine_version": (
                ROLLOVER_ENGINE_VERSION
            ),
            "status": (
                ROLLOVER_STATUS_INTENT
            ),
            "request_id": (
                request["request_id"]
            ),
            "created_at": (
                created_at
            ),
            "code_revision": (
                code_revision
            ),
            "predecessor_epoch_id": (
                predecessor_epoch_id
            ),
            "new_epoch_id": (
                new_epoch_id
            ),
            "automatic_champion_promotion_allowed": False,
            "simulation_only": True,
        }

        _atomic_write_json(
            state_path,
            state,
        )

    elif (
        state.get("request_id")
        != request["request_id"]
    ):
        raise ProductionPaperRolloverError(
            "Another rollover request "
            "is already in progress."
        )

    archive_hint = (
        data_dir
        / PRODUCTION_PAPER_ARCHIVE_DIRECTORY
        / str(
            state[
                "predecessor_epoch_id"
            ]
        )
    )

    if (
        state.get("status")
        == ROLLOVER_STATUS_APPLYING
    ):
        archive_dir = Path(
            str(
                state["archive_dir"]
            )
        )

        _restore_from_archive(
            data_dir,
            archive_dir,
        )

        state["status"] = (
            ROLLOVER_STATUS_PREPARED
        )

        state["recovered_at"] = (
            _utc_now()
        )

        _atomic_write_json(
            state_path,
            state,
        )

    if (
        state.get("status")
        == ROLLOVER_STATUS_INTENT
    ):
        if archive_hint.exists():
            verify_epoch_archive(
                archive_hint
            )

            archive_dir = (
                archive_hint
            )

        else:
            archive_dir = (
                archive_production_epoch(
                    data_dir=data_dir,
                    epoch_id=str(
                        state[
                            "predecessor_epoch_id"
                        ]
                    ),
                    writer_stopped=True,
                    code_revision=(
                        code_revision
                    ),
                    archived_at=str(
                        state[
                            "created_at"
                        ]
                    ),
                )
            )

            verify_epoch_archive(
                archive_dir
            )

        staging_root = (
            data_dir
            / ROLLOVER_STAGING_DIRECTORY
            / request["request_id"]
        )

        staging_root.mkdir(
            parents=True,
            exist_ok=True,
        )

        bundle_dir = (
            _find_existing_bundle(
                staging_root,
                str(
                    state[
                        "new_epoch_id"
                    ]
                ),
            )
        )

        if bundle_dir is None:
            bundle_dir = (
                build_fresh_epoch_bundle(
                    data_dir=data_dir,
                    predecessor_archive_dir=(
                        archive_dir
                    ),
                    staging_root=(
                        staging_root
                    ),
                    epoch_id=str(
                        state[
                            "new_epoch_id"
                        ]
                    ),
                    created_at=str(
                        state[
                            "created_at"
                        ]
                    ),
                    code_revision=(
                        code_revision
                    ),
                    validation_run_id=None,
                )
            )

        verify_fresh_epoch_bundle(
            bundle_dir
        )

        state["archive_dir"] = (
            str(archive_dir)
        )

        state["bundle_dir"] = (
            str(bundle_dir)
        )

        state["status"] = (
            ROLLOVER_STATUS_PREPARED
        )

        state["prepared_at"] = (
            _utc_now()
        )

        _atomic_write_json(
            state_path,
            state,
        )

    if (
        state.get("status")
        != ROLLOVER_STATUS_PREPARED
    ):
        raise ProductionPaperRolloverError(
            "Unsupported rollover recovery "
            f"status: "
            f"{state.get('status')!r}."
        )

    archive_dir = Path(
        str(
            state["archive_dir"]
        )
    )

    bundle_dir = Path(
        str(
            state["bundle_dir"]
        )
    )

    verify_epoch_archive(
        archive_dir
    )

    verify_fresh_epoch_bundle(
        bundle_dir
    )

    active_challenger = _load_json(
        data_dir
        / "challenger_test_state.json",
        None,
    )

    if isinstance(
        active_challenger,
        dict,
    ):
        state[
            "active_challenger_before_rollover"
        ] = {
            "test_id": (
                active_challenger.get(
                    "test_id"
                )
            ),
            "proposal_id": (
                active_challenger.get(
                    "proposal_id"
                )
            ),
            "status": (
                active_challenger.get(
                    "status"
                )
            ),
        }

    else:
        state[
            "active_challenger_before_rollover"
        ] = None

    state["status"] = (
        ROLLOVER_STATUS_APPLYING
    )

    state["applying_at"] = (
        _utc_now()
    )

    _atomic_write_json(
        state_path,
        state,
    )

    try:
        for filename in (
            STAGED_REPLACEMENT_FILES
        ):
            source = _find_unique(
                bundle_dir,
                filename,
            )

            _copy_atomic(
                source,
                data_dir / filename,
            )

        if isinstance(
            active_challenger,
            dict,
        ):
            _mark_active_proposal_stale(
                data_dir,
                active_challenger,
                epoch_id=str(
                    state[
                        "new_epoch_id"
                    ]
                ),
                stale_at=_utc_now(),
            )

        challenger_state_path = (
            data_dir
            / "challenger_test_state.json"
        )

        if challenger_state_path.exists():
            challenger_state_path.unlink()

        initial_boundary = (
            _verify_fresh_active_state(
                data_dir,
                str(
                    state["new_epoch_id"]
                ),
            )
        )

    except Exception:
        _restore_from_archive(
            data_dir,
            archive_dir,
        )

        state["status"] = (
            ROLLOVER_STATUS_PREPARED
        )

        state[
            "last_recovery_at"
        ] = _utc_now()

        _atomic_write_json(
            state_path,
            state,
        )

        raise

    state["initial_boundary"] = (
        initial_boundary
    )

    state["status"] = (
        ROLLOVER_STATUS_COMPLETED
    )

    state["completed_at"] = (
        _utc_now()
    )

    state[
        "automatic_champion_promotion_allowed"
    ] = False

    state["simulation_only"] = True

    _atomic_write_json(
        state_path,
        state,
    )

    lineage = _load_json(
        data_dir
        / EPOCH_LINEAGE_FILENAME,
        {},
    )

    return {
        "status": (
            ROLLOVER_STATUS_COMPLETED
        ),
        "idempotent_replay": False,
        "request_id": (
            request["request_id"]
        ),
        "new_epoch_id": (
            state["new_epoch_id"]
        ),
        "validation_run_id": (
            lineage.get(
                "validation_run_id"
            )
        ),
        "archive_dir": (
            state["archive_dir"]
        ),
    }


def _active_epoch_context(
    data_dir: Path,
) -> dict[str, Any] | None:
    lineage_path = (
        data_dir
        / EPOCH_LINEAGE_FILENAME
    )

    if not lineage_path.exists():
        return None

    lineage = _load_json(
        lineage_path,
        {},
    )

    epoch_id = lineage.get(
        "epoch_id"
    )

    validation_run_id = lineage.get(
        "validation_run_id"
    )

    if (
        not epoch_id
        or not validation_run_id
    ):
        raise ProductionPaperRolloverError(
            "Active production-paper epoch "
            "lineage is incomplete."
        )

    if (
        lineage.get(
            "automatic_champion_promotion_allowed"
        )
        is not False
    ):
        raise ProductionPaperRolloverError(
            "Active epoch does not preserve "
            "the manual Champion gate."
        )

    return {
        "status": "ACTIVE_EPOCH",
        "new_epoch_id": epoch_id,
        "validation_run_id": (
            validation_run_id
        ),
    }


def perform_startup_rollover_if_requested(
    request_path: Path,
) -> dict[str, Any]:
    request_path = Path(
        request_path
    )

    if (
        os.environ.get(
            "RAILWAY_ENVIRONMENT_NAME"
        )
        != "production"
    ):
        return {
            "status": (
                "IGNORED_NON_PRODUCTION"
            )
        }

    data_dir = Path(
        os.environ.get(
            "DATA_DIR",
            "",
        )
    )

    if not request_path.exists():
        active = (
            _active_epoch_context(
                data_dir
            )
        )

        if active is not None:
            return active

        return {
            "status": "NOT_REQUESTED"
        }

    request = _load_json(
        request_path,
        None,
    )

    revision = os.environ.get(
        "RAILWAY_GIT_COMMIT_SHA",
        "",
    ).strip()

    if not revision:
        raise ProductionPaperRolloverError(
            "RAILWAY_GIT_COMMIT_SHA is "
            "required for a production rollover."
        )

    return execute_rollover(
        data_dir=data_dir,
        request=request,
        code_revision=revision,
        enforce_railway=True,
    )
