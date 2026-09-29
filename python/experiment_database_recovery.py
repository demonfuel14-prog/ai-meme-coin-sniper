from __future__ import annotations

import hashlib
import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from python.experiment_database import (
    EXPERIMENT_DATABASE_PATH,
    validate_experiment_database,
)
from python.experiment_database_backfill import backfill_experiment_history

EXPERIMENT_DATABASE_RECOVERY_VERSION = "experiment_database_recovery_v1"

RECOVERY_PREPARED = "PREPARED"
RECOVERY_REBUILT = "REBUILT"
RECOVERY_INSTALLING = "INSTALLING"
RECOVERY_COMPLETED = "COMPLETED"

RECOVERY_STATUSES = {
    RECOVERY_PREPARED,
    RECOVERY_REBUILT,
    RECOVERY_INSTALLING,
    RECOVERY_COMPLETED,
}

DATABASE_CONTROL_AUTHORITY = False
AUTOMATIC_CHAMPION_PROMOTION_ALLOWED = False
UNATTENDED_PROMOTION_ALLOWED = False
AUTOMATIC_ROLLBACK_ALLOWED = False
REAL_MONEY_EXECUTION_ALLOWED = False


class ExperimentDatabaseRecoveryError(RuntimeError):
    pass


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()

    with path.open("rb") as handle:
        for chunk in iter(
            lambda: handle.read(1024 * 1024),
            b"",
        ):
            digest.update(chunk)

    return digest.hexdigest()


def _canonical_json(value: Any) -> str:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )


def _sha256_payload(value: Any) -> str:
    return hashlib.sha256(
        _canonical_json(value).encode("utf-8")
    ).hexdigest()


def _atomic_write_json(
    path: Path,
    payload: dict[str, Any],
) -> None:
    path = Path(path)
    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary = path.with_name(
        f".{path.name}.{uuid.uuid4().hex}.tmp"
    )

    encoded = (
        json.dumps(
            payload,
            sort_keys=True,
            indent=2,
            ensure_ascii=False,
        )
        + "\n"
    ).encode("utf-8")

    try:
        with temporary.open("xb") as handle:
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())

        os.replace(
            temporary,
            path,
        )

    finally:
        if temporary.exists():
            temporary.unlink()


def build_recovery_state_path(
    database_path: str | Path = EXPERIMENT_DATABASE_PATH,
) -> Path:
    database_path = Path(database_path)

    return database_path.with_name(
        "experiment_database_recovery_state.json"
    )


def build_recovery_candidate_path(
    database_path: str | Path = EXPERIMENT_DATABASE_PATH,
) -> Path:
    database_path = Path(database_path)

    return Path(
        str(database_path)
        + ".recovery-candidate"
    )


def _source_paths(
    source_data_dir: Path,
) -> list[Path]:
    paths: list[Path] = []

    history = (
        source_data_dir
        / "experiment_history.json"
    )

    if history.is_file():
        paths.append(history)

    active = (
        source_data_dir
        / "challenger_test_state.json"
    )

    if active.is_file():
        paths.append(active)

    results = (
        source_data_dir
        / "challenger_test_results"
    )

    if results.is_dir():
        paths.extend(
            sorted(
                results.glob("*.json")
            )
        )

    return sorted(
        set(paths),
        key=lambda item: (
            item
            .relative_to(source_data_dir)
            .as_posix()
        ),
    )


def build_authoritative_source_manifest(
    source_data_dir: str | Path,
) -> dict[str, Any]:
    source_data_dir = Path(
        source_data_dir
    )

    if not source_data_dir.is_dir():
        raise ExperimentDatabaseRecoveryError(
            "authoritative source directory does not exist"
        )

    paths = _source_paths(
        source_data_dir
    )

    if not paths:
        raise ExperimentDatabaseRecoveryError(
            "no authoritative experiment histories found"
        )

    records: list[dict[str, Any]] = []

    for path in paths:
        relative = (
            path
            .relative_to(source_data_dir)
            .as_posix()
        )

        records.append(
            {
                "source_locator": relative,
                "size_bytes": path.stat().st_size,
                "sha256": _sha256_file(path),
            }
        )

    fingerprint = _sha256_payload(
        records
    )

    return {
        "recovery_version":
            EXPERIMENT_DATABASE_RECOVERY_VERSION,
        "source_count": len(records),
        "sources": records,
        "fingerprint": fingerprint,
    }


def inspect_experiment_database_health(
    database_path: str | Path = EXPERIMENT_DATABASE_PATH,
) -> dict[str, Any]:
    database_path = Path(
        database_path
    )

    if not database_path.exists():
        return {
            "health": "MISSING",
            "database_path": str(database_path),
            "sha256": None,
            "validation": None,
            "error": None,
        }

    if not database_path.is_file():
        return {
            "health": "INVALID",
            "database_path": str(database_path),
            "sha256": None,
            "validation": None,
            "error":
                "database path is not a file",
        }

    digest = _sha256_file(
        database_path
    )

    try:
        validation = (
            validate_experiment_database(
                database_path
            )
        )

    except Exception as exc:
        return {
            "health": "INVALID",
            "database_path": str(database_path),
            "sha256": digest,
            "validation": None,
            "error":
                f"{type(exc).__name__}: {exc}",
        }

    return {
        "health": "HEALTHY",
        "database_path": str(database_path),
        "sha256": digest,
        "validation": validation,
        "error": None,
    }


def _validate_state(
    payload: Any,
) -> dict[str, Any]:
    if not isinstance(
        payload,
        dict,
    ):
        raise ExperimentDatabaseRecoveryError(
            "recovery state must be a JSON object"
        )

    if (
        payload.get("recovery_version")
        != EXPERIMENT_DATABASE_RECOVERY_VERSION
    ):
        raise ExperimentDatabaseRecoveryError(
            "recovery state version mismatch"
        )

    if (
        payload.get("status")
        not in RECOVERY_STATUSES
    ):
        raise ExperimentDatabaseRecoveryError(
            "invalid recovery state status"
        )

    for field in (
        "recovery_id",
        "database_path",
        "candidate_path",
        "source_manifest_fingerprint",
        "started_at",
        "updated_at",
    ):
        value = payload.get(field)

        if (
            not isinstance(value, str)
            or not value
        ):
            raise ExperimentDatabaseRecoveryError(
                "invalid recovery state field: "
                + field
            )

    if not isinstance(
        payload.get("source_manifest"),
        dict,
    ):
        raise ExperimentDatabaseRecoveryError(
            "recovery state source manifest missing"
        )

    return dict(payload)


def load_experiment_database_recovery_state(
    recovery_path: str | Path,
) -> dict[str, Any] | None:
    recovery_path = Path(
        recovery_path
    )

    if not recovery_path.exists():
        return None

    if not recovery_path.is_file():
        raise ExperimentDatabaseRecoveryError(
            "recovery state path is not a file"
        )

    try:
        payload = json.loads(
            recovery_path.read_text(
                encoding="utf-8"
            )
        )

    except Exception as exc:
        raise ExperimentDatabaseRecoveryError(
            "could not load recovery state"
        ) from exc

    return _validate_state(
        payload
    )


def _write_state(
    recovery_path: Path,
    state: dict[str, Any],
    *,
    status: str,
    **changes: Any,
) -> dict[str, Any]:
    if status not in RECOVERY_STATUSES:
        raise ExperimentDatabaseRecoveryError(
            "invalid recovery transition"
        )

    updated = dict(state)
    updated.update(changes)
    updated["status"] = status
    updated["updated_at"] = _utc_now()

    _atomic_write_json(
        recovery_path,
        updated,
    )

    return updated


def _assert_manifest_unchanged(
    state: dict[str, Any],
    manifest: dict[str, Any],
) -> None:
    if (
        state.get(
            "source_manifest_fingerprint"
        )
        != manifest.get("fingerprint")
        or state.get("source_manifest")
        != manifest
    ):
        raise ExperimentDatabaseRecoveryError(
            "authoritative source histories changed during recovery"
        )


def _assert_paths(
    state: dict[str, Any],
    database_path: Path,
    candidate_path: Path,
) -> None:
    if (
        state.get("database_path")
        != str(database_path)
    ):
        raise ExperimentDatabaseRecoveryError(
            "recovery state database path mismatch"
        )

    if (
        state.get("candidate_path")
        != str(candidate_path)
    ):
        raise ExperimentDatabaseRecoveryError(
            "recovery state candidate path mismatch"
        )


def _new_state(
    *,
    database_path: Path,
    candidate_path: Path,
    manifest: dict[str, Any],
    health: dict[str, Any],
) -> dict[str, Any]:
    now = _utc_now()

    return {
        "recovery_version":
            EXPERIMENT_DATABASE_RECOVERY_VERSION,
        "recovery_id":
            "database_recovery_"
            + uuid.uuid4().hex,
        "status":
            RECOVERY_PREPARED,
        "database_path":
            str(database_path),
        "candidate_path":
            str(candidate_path),
        "source_manifest":
            manifest,
        "source_manifest_fingerprint":
            manifest["fingerprint"],
        "original_database_health":
            health["health"],
        "original_database_sha256":
            health["sha256"],
        "candidate_sha256":
            None,
        "installed_database_sha256":
            None,
        "started_at":
            now,
        "updated_at":
            now,
        "database_control_authority":
            False,
        "automatic_champion_promotion_allowed":
            False,
        "unattended_promotion_allowed":
            False,
        "automatic_rollback_allowed":
            False,
        "real_money_execution_allowed":
            False,
    }


def _validate_candidate(
    candidate_path: Path,
    expected_sha256: str | None = None,
) -> str:
    if not candidate_path.is_file():
        raise ExperimentDatabaseRecoveryError(
            "recovery candidate is missing"
        )

    try:
        validate_experiment_database(
            candidate_path
        )

    except Exception as exc:
        raise ExperimentDatabaseRecoveryError(
            "recovery candidate failed database validation"
        ) from exc

    digest = _sha256_file(
        candidate_path
    )

    if (
        expected_sha256 is not None
        and digest != expected_sha256
    ):
        raise ExperimentDatabaseRecoveryError(
            "recovery candidate hash mismatch"
        )

    return digest


def _rebuild_candidate(
    *,
    candidate_path: Path,
    source_data_dir: Path,
) -> dict[str, Any]:
    if candidate_path.exists():
        raise ExperimentDatabaseRecoveryError(
            "recovery candidate already exists before rebuild"
        )

    try:
        result = (
            backfill_experiment_history(
                database_path=candidate_path,
                source_data_dir=source_data_dir,
            )
        )

    except Exception as exc:
        raise ExperimentDatabaseRecoveryError(
            "authoritative database rebuild failed"
        ) from exc

    _validate_candidate(
        candidate_path
    )

    return result


def _remove_invalid_prepared_candidate(
    candidate_path: Path,
) -> None:
    if not candidate_path.exists():
        return

    health = (
        inspect_experiment_database_health(
            candidate_path
        )
    )

    if health["health"] == "HEALTHY":
        return

    if candidate_path.is_file():
        candidate_path.unlink()
        return

    raise ExperimentDatabaseRecoveryError(
        "invalid recovery candidate cannot be safely removed"
    )


def _complete_installed_state(
    *,
    recovery_path: Path,
    state: dict[str, Any],
    database_path: Path,
    candidate_path: Path,
) -> dict[str, Any]:
    expected = state.get(
        "candidate_sha256"
    )

    if (
        not isinstance(expected, str)
        or not expected
    ):
        raise ExperimentDatabaseRecoveryError(
            "installing recovery has no candidate hash"
        )

    health = (
        inspect_experiment_database_health(
            database_path
        )
    )

    if (
        health["health"] != "HEALTHY"
        or health["sha256"] != expected
    ):
        raise ExperimentDatabaseRecoveryError(
            "installed database does not match recovery candidate"
        )

    if candidate_path.exists():
        candidate_health = (
            inspect_experiment_database_health(
                candidate_path
            )
        )

        if (
            candidate_health["health"]
            == "HEALTHY"
            and candidate_health["sha256"]
            == expected
        ):
            candidate_path.unlink()

        else:
            raise ExperimentDatabaseRecoveryError(
                "unexpected recovery candidate remains after install"
            )

    return _write_state(
        recovery_path,
        state,
        status=RECOVERY_COMPLETED,
        installed_database_sha256=expected,
        completed_at=_utc_now(),
    )


def _install_candidate(
    *,
    recovery_path: Path,
    state: dict[str, Any],
    database_path: Path,
    candidate_path: Path,
) -> dict[str, Any]:
    expected = _validate_candidate(
        candidate_path,
        state.get("candidate_sha256"),
    )

    state = _write_state(
        recovery_path,
        state,
        status=RECOVERY_INSTALLING,
        candidate_sha256=expected,
        installing_at=_utc_now(),
    )

    database_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    os.replace(
        candidate_path,
        database_path,
    )

    try:
        validate_experiment_database(
            database_path
        )

    except Exception as exc:
        raise ExperimentDatabaseRecoveryError(
            "installed recovered database failed validation"
        ) from exc

    installed = _sha256_file(
        database_path
    )

    if installed != expected:
        raise ExperimentDatabaseRecoveryError(
            "installed recovered database hash mismatch"
        )

    return _write_state(
        recovery_path,
        state,
        status=RECOVERY_COMPLETED,
        installed_database_sha256=installed,
        completed_at=_utc_now(),
    )


def _result(
    state: dict[str, Any],
    *,
    recovery_performed: bool,
) -> dict[str, Any]:
    return {
        "recovery_version":
            EXPERIMENT_DATABASE_RECOVERY_VERSION,
        "status":
            state["status"],
        "recovery_id":
            state["recovery_id"],
        "recovery_performed":
            recovery_performed,
        "database_sha256":
            state.get(
                "installed_database_sha256"
            ),
        "source_manifest_fingerprint":
            state[
                "source_manifest_fingerprint"
            ],
        "database_control_authority":
            False,
        "automatic_champion_promotion_allowed":
            False,
        "unattended_promotion_allowed":
            False,
        "automatic_rollback_allowed":
            False,
        "real_money_execution_allowed":
            False,
    }


def recover_experiment_database(
    *,
    database_path: str | Path = EXPERIMENT_DATABASE_PATH,
    source_data_dir: str | Path,
    recovery_path: str | Path | None = None,
) -> dict[str, Any]:
    database_path = Path(
        database_path
    )

    source_data_dir = Path(
        source_data_dir
    )

    recovery_path = (
        Path(recovery_path)
        if recovery_path is not None
        else build_recovery_state_path(
            database_path
        )
    )

    candidate_path = (
        build_recovery_candidate_path(
            database_path
        )
    )

    manifest = (
        build_authoritative_source_manifest(
            source_data_dir
        )
    )

    health = (
        inspect_experiment_database_health(
            database_path
        )
    )

    state = (
        load_experiment_database_recovery_state(
            recovery_path
        )
    )

    if state is not None:
        _assert_paths(
            state,
            database_path,
            candidate_path,
        )

    if (
        state is not None
        and state["status"]
        != RECOVERY_COMPLETED
    ):
        _assert_manifest_unchanged(
            state,
            manifest,
        )

        if state["status"] in {
            RECOVERY_PREPARED,
            RECOVERY_REBUILT,
        }:
            if (
                health["health"]
                != state.get(
                    "original_database_health"
                )
                or health["sha256"]
                != state.get(
                    "original_database_sha256"
                )
            ):
                raise ExperimentDatabaseRecoveryError(
                    "database target changed before recovery installation"
                )

        if (
            state["status"]
            == RECOVERY_INSTALLING
        ):
            expected = state.get(
                "candidate_sha256"
            )

            if (
                health["health"]
                == "HEALTHY"
                and isinstance(
                    expected,
                    str,
                )
                and health["sha256"]
                == expected
            ):
                state = (
                    _complete_installed_state(
                        recovery_path=recovery_path,
                        state=state,
                        database_path=database_path,
                        candidate_path=candidate_path,
                    )
                )

                return _result(
                    state,
                    recovery_performed=False,
                )

            _validate_candidate(
                candidate_path,
                expected,
            )

            state = _install_candidate(
                recovery_path=recovery_path,
                state=state,
                database_path=database_path,
                candidate_path=candidate_path,
            )

            return _result(
                state,
                recovery_performed=True,
            )

        if (
            health["health"]
            == "HEALTHY"
        ):
            raise ExperimentDatabaseRecoveryError(
                "database became healthy during an unfinished recovery before INSTALLING state"
            )

        if (
            state["status"]
            == RECOVERY_PREPARED
        ):
            if candidate_path.exists():
                candidate_health = (
                    inspect_experiment_database_health(
                        candidate_path
                    )
                )

                if (
                    candidate_health["health"]
                    == "HEALTHY"
                ):
                    candidate_hash = (
                        candidate_health[
                            "sha256"
                        ]
                    )

                    state = _write_state(
                        recovery_path,
                        state,
                        status=RECOVERY_REBUILT,
                        candidate_sha256=candidate_hash,
                    )

                else:
                    _remove_invalid_prepared_candidate(
                        candidate_path
                    )

            if (
                state["status"]
                == RECOVERY_PREPARED
            ):
                _rebuild_candidate(
                    candidate_path=candidate_path,
                    source_data_dir=source_data_dir,
                )

                candidate_hash = (
                    _validate_candidate(
                        candidate_path
                    )
                )

                _assert_manifest_unchanged(
                    state,
                    build_authoritative_source_manifest(
                        source_data_dir
                    ),
                )

                state = _write_state(
                    recovery_path,
                    state,
                    status=RECOVERY_REBUILT,
                    candidate_sha256=candidate_hash,
                )

        if (
            state["status"]
            == RECOVERY_REBUILT
        ):
            _validate_candidate(
                candidate_path,
                state.get(
                    "candidate_sha256"
                ),
            )

            state = _install_candidate(
                recovery_path=recovery_path,
                state=state,
                database_path=database_path,
                candidate_path=candidate_path,
            )

            return _result(
                state,
                recovery_performed=True,
            )

        raise ExperimentDatabaseRecoveryError(
            "unsupported unfinished recovery state"
        )

    if health["health"] == "HEALTHY":
        if (
            state is not None
            and state["status"]
            == RECOVERY_COMPLETED
        ):
            installed = state.get(
                "installed_database_sha256"
            )

            if (
                installed
                != health["sha256"]
            ):
                raise ExperimentDatabaseRecoveryError(
                    "healthy database does not match completed recovery journal"
                )

            _assert_manifest_unchanged(
                state,
                manifest,
            )

            return _result(
                state,
                recovery_performed=False,
            )

        return {
            "recovery_version":
                EXPERIMENT_DATABASE_RECOVERY_VERSION,
            "status":
                "HEALTHY",
            "recovery_id":
                None,
            "recovery_performed":
                False,
            "database_sha256":
                health["sha256"],
            "source_manifest_fingerprint":
                manifest["fingerprint"],
            "database_control_authority":
                False,
            "automatic_champion_promotion_allowed":
                False,
            "unattended_promotion_allowed":
                False,
            "automatic_rollback_allowed":
                False,
            "real_money_execution_allowed":
                False,
        }

    if candidate_path.exists():
        raise ExperimentDatabaseRecoveryError(
            "orphaned recovery candidate exists without active recovery"
        )

    state = _new_state(
        database_path=database_path,
        candidate_path=candidate_path,
        manifest=manifest,
        health=health,
    )

    _atomic_write_json(
        recovery_path,
        state,
    )

    _rebuild_candidate(
        candidate_path=candidate_path,
        source_data_dir=source_data_dir,
    )

    candidate_hash = (
        _validate_candidate(
            candidate_path
        )
    )

    _assert_manifest_unchanged(
        state,
        build_authoritative_source_manifest(
            source_data_dir
        ),
    )

    state = _write_state(
        recovery_path,
        state,
        status=RECOVERY_REBUILT,
        candidate_sha256=candidate_hash,
    )

    state = _install_candidate(
        recovery_path=recovery_path,
        state=state,
        database_path=database_path,
        candidate_path=candidate_path,
    )

    return _result(
        state,
        recovery_performed=True,
    )