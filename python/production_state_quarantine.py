from __future__ import annotations

import hashlib
import json
import shutil
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

QUARANTINE_VERSION = "production_state_quarantine_v1"
QUARANTINE_DIRECTORY = "backups/production_state_quarantine"
STALE_SUFFIXES = (".tmp", ".partial", ".pending")

class ProductionStateQuarantineError(RuntimeError):
    pass


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json_checked(path: Path, expected_type: type | tuple[type, ...] | None = None) -> Any:
    path = Path(path)
    try:
        with path.open("r", encoding="utf-8-sig") as handle:
            value = json.load(handle)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ProductionStateQuarantineError(f"Unsafe JSON state: {path}") from exc
    if expected_type is not None and not isinstance(value, expected_type):
        raise ProductionStateQuarantineError(f"Unexpected JSON type: {path}")
    return value


def quarantine_snapshot(path: Path, *, reason: str, quarantine_root: Path | None = None) -> Path:
    source = Path(path)
    if not source.is_file():
        raise ProductionStateQuarantineError(f"Cannot quarantine missing file: {source}")
    root = Path(quarantine_root) if quarantine_root is not None else source.parent / QUARANTINE_DIRECTORY
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    target = root / f"{stamp}_{uuid.uuid4().hex[:8]}_{source.name}"
    target.mkdir(parents=True, exist_ok=False)
    copied = target / source.name
    shutil.copyfile(source, copied)
    if copied.read_bytes() != source.read_bytes():
        raise ProductionStateQuarantineError("Quarantine copy differs from source bytes")
    manifest = {
        "version": QUARANTINE_VERSION,
        "created_at": _utc_now(),
        "source_name": source.name,
        "reason": str(reason),
        "bytes": copied.stat().st_size,
        "sha256": sha256_file(copied),
        "source_preserved": True,
    }
    manifest_path = target / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (target / "manifest.sha256").write_text(sha256_file(manifest_path) + "\n", encoding="ascii")
    return target


def validate_or_quarantine_json(path: Path, *, expected_type: type | tuple[type, ...] | None = None, quarantine_root: Path | None = None) -> Any:
    try:
        return load_json_checked(path, expected_type)
    except ProductionStateQuarantineError as exc:
        quarantine_snapshot(path, reason=str(exc), quarantine_root=quarantine_root)
        raise


def find_stale_artifacts(data_dir: Path, *, older_than_seconds: float = 900.0, now: float | None = None) -> list[Path]:
    base = Path(data_dir)
    current = time.time() if now is None else float(now)
    stale: list[Path] = []
    if not base.exists():
        return stale
    for path in base.iterdir():
        if not path.is_file() or not path.name.endswith(STALE_SUFFIXES):
            continue

        # Atomic writers intentionally create dot-prefixed scratch files
        # (for example .phase16_monitoring_state.json.<random>.tmp). A live
        # writer can keep one of these around while fsync/replace is in
        # progress. Read-only readiness checks must never classify an active
        # scratch file as stale merely because a long-running write began
        # before the age threshold.
        #
        # Only treat a scratch artifact as stale when its mtime is old enough
        # AND its size/mtime remain stable across a second stat. This keeps
        # readiness non-destructive and avoids false CRITICAL incidents while
        # preserving detection of genuinely abandoned artifacts.
        try:
            first = path.stat()
        except FileNotFoundError:
            continue
        age = current - first.st_mtime
        if age < older_than_seconds:
            continue
        try:
            second = path.stat()
        except FileNotFoundError:
            continue
        if (
            first.st_mtime_ns == second.st_mtime_ns
            and first.st_size == second.st_size
        ):
            stale.append(path)
    return sorted(stale, key=lambda item: item.name)