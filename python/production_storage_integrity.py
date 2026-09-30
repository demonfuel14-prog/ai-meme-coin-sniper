from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from python.production_paper_archive import verify_epoch_archive

STORAGE_INTEGRITY_VERSION = "production_storage_integrity_v1"

class ProductionStorageIntegrityError(RuntimeError):
    pass


def verify_production_storage(data_dir: Path, *, verify_archive: bool = True) -> dict[str, Any]:
    base = Path(data_dir)
    if not base.is_dir():
        raise ProductionStorageIntegrityError("Production data directory is missing")
    required = (
        "paper_trade_history.json",
        "production_paper_epoch.json",
        "production_paper_rollover_state.json",
    )
    missing = [name for name in required if not (base / name).is_file()]
    if missing:
        raise ProductionStorageIntegrityError("Missing production state: " + ", ".join(missing))
    for name in required:
        try:
            json.loads((base / name).read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ProductionStorageIntegrityError(f"Unreadable production JSON: {name}") from exc
    execution_path = base / "simulated_execution_history.jsonl"
    if execution_path.is_file():
        line_number = 0
        try:
            with execution_path.open("r", encoding="utf-8-sig") as handle:
                for line_number, line in enumerate(handle, start=1):
                    if line.strip():
                        json.loads(line)
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ProductionStorageIntegrityError(
                f"Unreadable execution JSONL near line {line_number}"
            ) from exc
    rollover = json.loads((base / "production_paper_rollover_state.json").read_text(encoding="utf-8-sig"))
    archive_verified = False
    archive_path = rollover.get("archive_dir")
    if verify_archive and archive_path:
        verify_epoch_archive(Path(archive_path))
        archive_verified = True
    usage = shutil.disk_usage(base)
    free_ratio = usage.free / usage.total if usage.total else 0.0
    healthy = free_ratio >= 0.02
    return {
        "version": STORAGE_INTEGRITY_VERSION,
        "healthy": healthy,
        "archive_verified": archive_verified,
        "free_bytes": usage.free,
        "total_bytes": usage.total,
        "free_ratio": free_ratio,
        "required_files_present": True,
    }