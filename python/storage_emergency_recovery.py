from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path


def _free_bytes(path: Path) -> int:
    try:
        return int(shutil.disk_usage(path).free)
    except Exception:
        return -1


def _remove_failed_quarantine_dirs(data_dir: Path) -> int:
    """
    Remove only failed production-state quarantine directories.

    These are generated quarantine copies, not the canonical production
    paper/champion/research state.
    """
    root = data_dir / "backups" / "production_state_quarantine"
    removed = 0

    if not root.is_dir():
        return removed

    for child in root.iterdir():
        try:
            if child.is_dir():
                shutil.rmtree(child)
                removed += 1
        except Exception as exc:
            print(
                f"[storage-recovery] could not remove {child}: {exc}",
                flush=True,
            )

    return removed


def _remove_root_scratch_files(data_dir: Path) -> int:
    """
    Remove only clearly temporary root-level write artifacts.
    """
    removed = 0

    for child in data_dir.iterdir():
        if not child.is_file():
            continue

        name = child.name

        temporary = (
            name.endswith(".tmp")
            or name.endswith(".partial")
            or name.endswith(".pending")
            or name.startswith(".write-")
            or ".write-" in name
        )

        if not temporary:
            continue

        try:
            child.unlink()
            removed += 1
        except Exception as exc:
            print(
                f"[storage-recovery] could not remove temp {child}: {exc}",
                flush=True,
            )

    return removed


def _preserve_corrupt_optional_history(data_dir: Path) -> str | None:
    """
    champion_challenger_history.json is OPTIONAL in production preflight.

    If it is invalid JSON, preserve its exact bytes using an atomic rename.
    No copy is made, which is important when disk space is constrained.
    """
    source = data_dir / "champion_challenger_history.json"

    if not source.is_file():
        return None

    try:
        with source.open("r", encoding="utf-8") as handle:
            value = json.load(handle)

        if not isinstance(value, list):
            raise ValueError("expected JSON list")

        return None

    except Exception as exc:
        destination = data_dir / (
            f"champion_challenger_history.corrupt-{int(time.time())}.json"
        )

        os.replace(source, destination)

        print(
            "[storage-recovery] preserved invalid optional history: "
            f"{source.name} -> {destination.name}; reason={exc}",
            flush=True,
        )

        return destination.name


def recover_storage(data_dir: str | os.PathLike[str]) -> dict:
    root = Path(data_dir)

    result = {
        "status": "SKIPPED",
        "data_dir": str(root),
        "free_before": -1,
        "free_after": -1,
        "quarantine_dirs_removed": 0,
        "scratch_files_removed": 0,
        "corrupt_history_preserved_as": None,
    }

    if not root.is_dir():
        return result

    result["free_before"] = _free_bytes(root)

    result["quarantine_dirs_removed"] = (
        _remove_failed_quarantine_dirs(root)
    )

    result["scratch_files_removed"] = (
        _remove_root_scratch_files(root)
    )

    result["corrupt_history_preserved_as"] = (
        _preserve_corrupt_optional_history(root)
    )

    result["free_after"] = _free_bytes(root)
    result["status"] = "COMPLETED"

    return result
