"""Guarded builder for a fresh production-paper epoch.

This module only builds an isolated staging bundle.

It does NOT:
- replace active Railway files;
- reset the local development paper account;
- delete historical evidence;
- change the Champion;
- enable automatic Champion promotion;
- perform live trading or wallet operations.
"""

from __future__ import annotations

from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
from typing import Any

from python.production_paper_archive import (
    ARCHIVE_MANIFEST_FILENAME,
    sha256_file,
    verify_epoch_archive,
)
from python.production_paper_epoch_lineage import (
    EPOCH_LINEAGE_FILENAME,
    PRODUCTION_PAPER_STARTING_BALANCE_USD,
    build_epoch_lineage,
    serialize_epoch_lineage,
    validate_epoch_lineage,
    validate_epoch_id,
)


FRESH_EPOCH_BUNDLE_VERSION = (
    "production_paper_fresh_epoch_bundle_v1"
)

ROLLOVER_PLAN_VERSION = (
    "production_paper_rollover_plan_v1"
)

BUNDLE_MANIFEST_FILENAME = (
    "fresh_epoch_bundle_manifest.json"
)

BUNDLE_MANIFEST_HASH_FILENAME = (
    "fresh_epoch_bundle_manifest.sha256"
)

ROLLOVER_PLAN_FILENAME = (
    "fresh_epoch_rollover_plan.json"
)

PAPER_HISTORY_FILENAME = (
    "paper_trade_history.json"
)

EXECUTION_HISTORY_FILENAME = (
    "simulated_execution_history.jsonl"
)

COMPARISON_HISTORY_FILENAME = (
    "champion_challenger_history.json"
)

SHADOW_HISTORY_FILENAME = (
    "champion_challenger_shadow_history.json"
)

DAILY_LIMIT_STATE_FILENAME = (
    "daily_limit_state.json"
)

DAILY_LIMIT_CONFIG_FILENAME = (
    "daily_limit_config.json"
)

STAGED_REPLACEMENT_FILES = (
    PAPER_HISTORY_FILENAME,
    EXECUTION_HISTORY_FILENAME,
    COMPARISON_HISTORY_FILENAME,
    SHADOW_HISTORY_FILENAME,
    DAILY_LIMIT_STATE_FILENAME,
    EPOCH_LINEAGE_FILENAME,
)

PRESERVE_IN_PLACE_FILES = (
    DAILY_LIMIT_CONFIG_FILENAME,
    "strategy_proposal_history.json",
    "experiment_history.json",
    "runtime_state.json",
    "scanner_state.json",
)

CONTROLLED_TRANSITION_FILES = (
    "challenger_test_state.json",
)

_HEX_SHA256_LENGTH = 64


class FreshEpochBuilderError(RuntimeError):
    """Raised when a fresh epoch cannot be built safely."""


def _json_bytes(
    value: Any,
) -> bytes:
    return (
        json.dumps(
            value,
            indent=2,
            sort_keys=True,
        )
        + "\n"
    ).encode("utf-8")


def _validate_timestamp(
    value: str,
) -> str:
    if not isinstance(value, str):
        raise FreshEpochBuilderError(
            "Timestamp must be a string."
        )

    try:
        parsed = datetime.fromisoformat(
            value.replace(
                "Z",
                "+00:00",
            )
        )
    except ValueError as exc:
        raise FreshEpochBuilderError(
            "Timestamp must be valid ISO-8601."
        ) from exc

    if parsed.tzinfo is None:
        raise FreshEpochBuilderError(
            "Timestamp must be timezone-aware."
        )

    return value


def build_fresh_paper_state(
    *,
    epoch_id: str,
    created_at: str,
) -> dict[str, Any]:
    """Build the exact fresh simulated portfolio state."""

    validate_epoch_id(epoch_id)
    _validate_timestamp(created_at)

    state = {
        "starting_balance": (
            PRODUCTION_PAPER_STARTING_BALANCE_USD
        ),
        "virtual_balance": (
            PRODUCTION_PAPER_STARTING_BALANCE_USD
        ),
        "open_positions": [],
        "closed_trades": [],
        "created_at": created_at,
        "updated_at": created_at,
        "epoch_id": epoch_id,
    }

    validate_fresh_paper_state(
        state,
        expected_epoch_id=epoch_id,
    )

    return state


def validate_fresh_paper_state(
    state: dict[str, Any],
    *,
    expected_epoch_id: str,
) -> dict[str, Any]:
    """Fail closed unless the portfolio is exactly fresh."""

    validate_epoch_id(expected_epoch_id)

    if not isinstance(state, dict):
        raise FreshEpochBuilderError(
            "Fresh paper state must be a dictionary."
        )

    required_keys = {
        "starting_balance",
        "virtual_balance",
        "open_positions",
        "closed_trades",
        "created_at",
        "updated_at",
        "epoch_id",
    }

    if set(state) != required_keys:
        raise FreshEpochBuilderError(
            "Fresh paper state contains missing "
            "or unexpected fields."
        )

    if (
        state["starting_balance"]
        != PRODUCTION_PAPER_STARTING_BALANCE_USD
    ):
        raise FreshEpochBuilderError(
            "Fresh starting balance must be "
            "exactly $1,000 simulated."
        )

    if (
        state["virtual_balance"]
        != PRODUCTION_PAPER_STARTING_BALANCE_USD
    ):
        raise FreshEpochBuilderError(
            "Fresh virtual balance must be "
            "exactly $1,000 simulated."
        )

    if state["open_positions"] != []:
        raise FreshEpochBuilderError(
            "Fresh epoch must have zero open positions."
        )

    if state["closed_trades"] != []:
        raise FreshEpochBuilderError(
            "Fresh epoch must have zero closed trades."
        )

    if state["epoch_id"] != expected_epoch_id:
        raise FreshEpochBuilderError(
            "Paper-state epoch ID mismatch."
        )

    _validate_timestamp(
        state["created_at"]
    )

    _validate_timestamp(
        state["updated_at"]
    )

    return state


def build_rollover_plan(
    *,
    epoch_id: str,
    validation_run_id: str,
) -> dict[str, Any]:
    """Describe the coordinated boundary without applying it."""

    validate_epoch_id(epoch_id)

    plan = {
        "plan_version": ROLLOVER_PLAN_VERSION,
        "epoch_id": epoch_id,
        "writer_policy": (
            "must_be_stopped_before_apply"
        ),
        "local_development_policy": (
            "never_modify"
        ),
        "historical_evidence_policy": (
            "archive_preserve"
        ),
        "champion_policy": (
            "preserve_current_champion"
        ),
        "automatic_champion_promotion_allowed": False,
        "held_out_basis_policy": (
            "preserve_dataset_start_new_validation_run"
        ),
        "validation_run_id": validation_run_id,
        "replace_from_bundle": list(
            STAGED_REPLACEMENT_FILES
        ),
        "preserve_in_place": list(
            PRESERVE_IN_PLACE_FILES
        ),
        "controlled_transition": list(
            CONTROLLED_TRANSITION_FILES
        ),
        "dashboard_scope": {
            "paper_account": epoch_id,
            "daily_simulation_limits": epoch_id,
            "execution_quality": epoch_id,
            "champion_vs_challenger": epoch_id,
            "held_out_validation": validation_run_id,
        },
    }

    validate_rollover_plan(plan)

    return plan


def validate_rollover_plan(
    plan: dict[str, Any],
) -> dict[str, Any]:
    """Validate the fresh-epoch transition contract."""

    if not isinstance(plan, dict):
        raise FreshEpochBuilderError(
            "Rollover plan must be a dictionary."
        )

    expected_keys = {
        "plan_version",
        "epoch_id",
        "writer_policy",
        "local_development_policy",
        "historical_evidence_policy",
        "champion_policy",
        "automatic_champion_promotion_allowed",
        "held_out_basis_policy",
        "validation_run_id",
        "replace_from_bundle",
        "preserve_in_place",
        "controlled_transition",
        "dashboard_scope",
    }

    if set(plan) != expected_keys:
        raise FreshEpochBuilderError(
            "Rollover plan contains missing "
            "or unexpected fields."
        )

    if (
        plan["plan_version"]
        != ROLLOVER_PLAN_VERSION
    ):
        raise FreshEpochBuilderError(
            "Unsupported rollover plan version."
        )

    epoch_id = validate_epoch_id(
        plan["epoch_id"]
    )

    if (
        plan["writer_policy"]
        != "must_be_stopped_before_apply"
    ):
        raise FreshEpochBuilderError(
            "Writer-stop protection was removed."
        )

    if (
        plan["local_development_policy"]
        != "never_modify"
    ):
        raise FreshEpochBuilderError(
            "Local development protection was removed."
        )

    if (
        plan["historical_evidence_policy"]
        != "archive_preserve"
    ):
        raise FreshEpochBuilderError(
            "Historical evidence must be preserved."
        )

    if (
        plan["champion_policy"]
        != "preserve_current_champion"
    ):
        raise FreshEpochBuilderError(
            "Current Champion must be preserved."
        )

    if (
        plan[
            "automatic_champion_promotion_allowed"
        ]
        is not False
    ):
        raise FreshEpochBuilderError(
            "Automatic Champion promotion "
            "must remain disabled."
        )

    if (
        plan["held_out_basis_policy"]
        != (
            "preserve_dataset_start_new_validation_run"
        )
    ):
        raise FreshEpochBuilderError(
            "Held-out dataset protection was removed."
        )

    validation_run_id = plan[
        "validation_run_id"
    ]

    if (
        not isinstance(validation_run_id, str)
        or not validation_run_id
    ):
        raise FreshEpochBuilderError(
            "validation_run_id is required."
        )

    if (
        tuple(plan["replace_from_bundle"])
        != STAGED_REPLACEMENT_FILES
    ):
        raise FreshEpochBuilderError(
            "Fresh replacement file set changed."
        )

    if (
        tuple(plan["preserve_in_place"])
        != PRESERVE_IN_PLACE_FILES
    ):
        raise FreshEpochBuilderError(
            "Preserved file set changed."
        )

    if (
        tuple(plan["controlled_transition"])
        != CONTROLLED_TRANSITION_FILES
    ):
        raise FreshEpochBuilderError(
            "Controlled transition file set changed."
        )

    expected_scope = {
        "paper_account": epoch_id,
        "daily_simulation_limits": epoch_id,
        "execution_quality": epoch_id,
        "champion_vs_challenger": epoch_id,
        "held_out_validation": validation_run_id,
    }

    if plan["dashboard_scope"] != expected_scope:
        raise FreshEpochBuilderError(
            "Dashboard scope does not match "
            "the fresh epoch."
        )

    return plan


def _build_payloads(
    *,
    lineage: dict[str, Any],
) -> dict[str, bytes]:
    validate_epoch_lineage(lineage)

    epoch_id = lineage["epoch_id"]
    created_at = lineage["created_at"]

    paper_state = build_fresh_paper_state(
        epoch_id=epoch_id,
        created_at=created_at,
    )

    plan = build_rollover_plan(
        epoch_id=epoch_id,
        validation_run_id=(
            lineage["validation_run_id"]
        ),
    )

    return {
        PAPER_HISTORY_FILENAME: (
            _json_bytes(paper_state)
        ),
        EXECUTION_HISTORY_FILENAME: b"",
        COMPARISON_HISTORY_FILENAME: b"[]\n",
        SHADOW_HISTORY_FILENAME: b"[]\n",
        DAILY_LIMIT_STATE_FILENAME: b"{}\n",
        EPOCH_LINEAGE_FILENAME: (
            serialize_epoch_lineage(lineage)
        ),
        ROLLOVER_PLAN_FILENAME: (
            _json_bytes(plan)
        ),
    }


def _fingerprint_bytes(
    payload: bytes,
) -> str:
    return hashlib.sha256(
        payload
    ).hexdigest()


def _write_payload_atomically(
    path: Path,
    payload: bytes,
) -> None:
    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temp_path: Path | None = None

    try:
        with tempfile.NamedTemporaryFile(
            "wb",
            dir=path.parent,
            prefix=f"{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
            temp_path = Path(handle.name)

        os.replace(
            temp_path,
            path,
        )

    finally:
        if (
            temp_path is not None
            and temp_path.exists()
        ):
            temp_path.unlink()


def _build_bundle_manifest(
    *,
    epoch_id: str,
    files: dict[str, bytes],
) -> dict[str, Any]:
    entries = []

    for filename in sorted(files):
        payload = files[filename]

        entries.append({
            "filename": filename,
            "size_bytes": len(payload),
            "sha256": _fingerprint_bytes(
                payload
            ),
        })

    return {
        "bundle_version": (
            FRESH_EPOCH_BUNDLE_VERSION
        ),
        "epoch_id": epoch_id,
        "file_count": len(entries),
        "files": entries,
    }


def build_fresh_epoch_bundle(
    *,
    data_dir: Path,
    predecessor_archive_dir: Path,
    staging_root: Path,
    epoch_id: str,
    created_at: str,
    code_revision: str,
    validation_run_id: str | None = None,
) -> Path:
    """Build a verified fresh epoch staging bundle.

    Active files in data_dir are read only.
    No active state is replaced by this function.
    """

    data_dir = Path(data_dir).resolve()
    predecessor_archive_dir = Path(
        predecessor_archive_dir
    ).resolve()
    staging_root = Path(
        staging_root
    ).resolve()

    validate_epoch_id(epoch_id)
    _validate_timestamp(created_at)

    if not data_dir.is_dir():
        raise FreshEpochBuilderError(
            f"Data directory missing: {data_dir}"
        )

    try:
        archive_relative_path = (
            predecessor_archive_dir
            .relative_to(data_dir)
            .as_posix()
        )
    except ValueError as exc:
        raise FreshEpochBuilderError(
            "Predecessor archive must be inside "
            "the protected data directory."
        ) from exc

    archive_manifest = verify_epoch_archive(
        predecessor_archive_dir
    )

    predecessor_epoch_id = (
        archive_manifest["epoch_id"]
    )

    predecessor_manifest_path = (
        predecessor_archive_dir
        / ARCHIVE_MANIFEST_FILENAME
    )

    predecessor_manifest_sha256 = (
        sha256_file(
            predecessor_manifest_path
        )
    )

    lineage = build_epoch_lineage(
        epoch_id=epoch_id,
        created_at=created_at,
        code_revision=code_revision,
        validation_run_id=validation_run_id,
        predecessor_epoch_id=(
            predecessor_epoch_id
        ),
        predecessor_archive_relative_path=(
            archive_relative_path
        ),
        predecessor_manifest_sha256=(
            predecessor_manifest_sha256
        ),
    )

    payloads = _build_payloads(
        lineage=lineage
    )

    final_dir = (
        staging_root
        / epoch_id
    )

    temp_dir = (
        staging_root
        / f".{epoch_id}.tmp"
    )

    if final_dir.exists():
        raise FileExistsError(
            f"Fresh epoch bundle already exists: "
            f"{final_dir}"
        )

    if temp_dir.exists():
        raise FileExistsError(
            f"Temporary fresh epoch bundle "
            f"already exists: {temp_dir}"
        )

    staging_root.mkdir(
        parents=True,
        exist_ok=True,
    )

    temp_dir.mkdir()

    try:
        for filename, payload in payloads.items():
            _write_payload_atomically(
                temp_dir / filename,
                payload,
            )

        manifest = _build_bundle_manifest(
            epoch_id=epoch_id,
            files=payloads,
        )

        manifest_bytes = _json_bytes(
            manifest
        )

        _write_payload_atomically(
            temp_dir
            / BUNDLE_MANIFEST_FILENAME,
            manifest_bytes,
        )

        manifest_hash = _fingerprint_bytes(
            manifest_bytes
        )

        _write_payload_atomically(
            temp_dir
            / BUNDLE_MANIFEST_HASH_FILENAME,
            (
                manifest_hash + "\n"
            ).encode("utf-8"),
        )

        verify_fresh_epoch_bundle(
            temp_dir
        )

        os.replace(
            temp_dir,
            final_dir,
        )

        verify_fresh_epoch_bundle(
            final_dir
        )

        return final_dir

    except Exception:
        if temp_dir.exists():
            shutil.rmtree(
                temp_dir,
                ignore_errors=True,
            )

        raise


def verify_fresh_epoch_bundle(
    bundle_dir: Path,
) -> dict[str, Any]:
    """Verify every staged file and fresh-state invariant."""

    bundle_dir = Path(bundle_dir)

    manifest_path = (
        bundle_dir
        / BUNDLE_MANIFEST_FILENAME
    )

    manifest_hash_path = (
        bundle_dir
        / BUNDLE_MANIFEST_HASH_FILENAME
    )

    if not manifest_path.is_file():
        raise FileNotFoundError(
            "Fresh epoch bundle manifest is missing."
        )

    if not manifest_hash_path.is_file():
        raise FileNotFoundError(
            "Fresh epoch bundle manifest hash is missing."
        )

    expected_manifest_hash = (
        manifest_hash_path
        .read_text(
            encoding="utf-8"
        )
        .strip()
    )

    if (
        len(expected_manifest_hash)
        != _HEX_SHA256_LENGTH
    ):
        raise FreshEpochBuilderError(
            "Fresh bundle manifest hash is invalid."
        )

    actual_manifest_hash = (
        sha256_file(
            manifest_path
        )
    )

    if (
        actual_manifest_hash
        != expected_manifest_hash
    ):
        raise FreshEpochBuilderError(
            "Fresh bundle manifest SHA-256 mismatch."
        )

    try:
        manifest = json.loads(
            manifest_path.read_text(
                encoding="utf-8"
            )
        )
    except json.JSONDecodeError as exc:
        raise FreshEpochBuilderError(
            "Fresh bundle manifest contains "
            "invalid JSON."
        ) from exc

    if (
        manifest.get("bundle_version")
        != FRESH_EPOCH_BUNDLE_VERSION
    ):
        raise FreshEpochBuilderError(
            "Unsupported fresh bundle version."
        )

    epoch_id = validate_epoch_id(
        manifest.get("epoch_id")
    )

    entries = manifest.get("files")

    if not isinstance(entries, list):
        raise FreshEpochBuilderError(
            "Fresh bundle manifest files "
            "must be a list."
        )

    expected_names = sorted(
        (
            *STAGED_REPLACEMENT_FILES,
            ROLLOVER_PLAN_FILENAME,
        )
    )

    actual_names = [
        entry.get("filename")
        for entry in entries
        if isinstance(entry, dict)
    ]

    if actual_names != expected_names:
        raise FreshEpochBuilderError(
            "Fresh bundle file set mismatch."
        )

    if manifest.get("file_count") != len(
        expected_names
    ):
        raise FreshEpochBuilderError(
            "Fresh bundle file count mismatch."
        )

    for entry in entries:
        filename = entry["filename"]
        path = bundle_dir / filename

        if not path.is_file():
            raise FileNotFoundError(
                f"Fresh bundle file missing: "
                f"{filename}"
            )

        if (
            path.stat().st_size
            != entry["size_bytes"]
        ):
            raise FreshEpochBuilderError(
                f"Fresh bundle size mismatch: "
                f"{filename}"
            )

        if (
            sha256_file(path)
            != entry["sha256"]
        ):
            raise FreshEpochBuilderError(
                f"Fresh bundle SHA-256 mismatch: "
                f"{filename}"
            )

    paper_state = json.loads(
        (
            bundle_dir
            / PAPER_HISTORY_FILENAME
        ).read_text(
            encoding="utf-8"
        )
    )

    validate_fresh_paper_state(
        paper_state,
        expected_epoch_id=epoch_id,
    )

    if (
        bundle_dir
        / EXECUTION_HISTORY_FILENAME
    ).read_bytes() != b"":
        raise FreshEpochBuilderError(
            "Fresh execution history "
            "must be empty."
        )

    comparison = json.loads(
        (
            bundle_dir
            / COMPARISON_HISTORY_FILENAME
        ).read_text(
            encoding="utf-8"
        )
    )

    if comparison != []:
        raise FreshEpochBuilderError(
            "Fresh Champion/Challenger "
            "comparison history must be empty."
        )

    shadow = json.loads(
        (
            bundle_dir
            / SHADOW_HISTORY_FILENAME
        ).read_text(
            encoding="utf-8"
        )
    )

    if shadow != []:
        raise FreshEpochBuilderError(
            "Fresh Champion/Challenger "
            "shadow history must be empty."
        )

    daily_state = json.loads(
        (
            bundle_dir
            / DAILY_LIMIT_STATE_FILENAME
        ).read_text(
            encoding="utf-8"
        )
    )

    if daily_state != {}:
        raise FreshEpochBuilderError(
            "Fresh daily-limit notification "
            "state must be empty."
        )

    lineage = json.loads(
        (
            bundle_dir
            / EPOCH_LINEAGE_FILENAME
        ).read_text(
            encoding="utf-8"
        )
    )

    validate_epoch_lineage(
        lineage
    )

    if lineage["epoch_id"] != epoch_id:
        raise FreshEpochBuilderError(
            "Lineage epoch ID mismatch."
        )

    plan = json.loads(
        (
            bundle_dir
            / ROLLOVER_PLAN_FILENAME
        ).read_text(
            encoding="utf-8"
        )
    )

    validate_rollover_plan(
        plan
    )

    if plan["epoch_id"] != epoch_id:
        raise FreshEpochBuilderError(
            "Rollover-plan epoch ID mismatch."
        )

    if (
        plan["validation_run_id"]
        != lineage["validation_run_id"]
    ):
        raise FreshEpochBuilderError(
            "Validation namespace mismatch."
        )

    return {
        "epoch_id": epoch_id,
        "starting_balance_usd": (
            paper_state["starting_balance"]
        ),
        "virtual_balance_usd": (
            paper_state["virtual_balance"]
        ),
        "open_positions": len(
            paper_state["open_positions"]
        ),
        "closed_trades": len(
            paper_state["closed_trades"]
        ),
        "realized_pnl_usd": 0.0,
        "unrealized_pnl_usd": 0.0,
        "execution_records": 0,
        "comparison_records": 0,
        "shadow_records": 0,
        "validation_run_id": (
            lineage["validation_run_id"]
        ),
        "automatic_champion_promotion_allowed": (
            lineage[
                "automatic_champion_promotion_allowed"
            ]
        ),
        "manifest_sha256": (
            actual_manifest_hash
        ),
    }
