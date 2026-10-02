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



def quarantine_and_relocate_stale_artifact(
    path: Path,
    *,
    reason: str,
    quarantine_root: Path | None = None,
) -> Path:
    """
    Recover an abandoned stale temporary artifact without
    discarding its bytes.

    The artifact is copied into quarantine and hash-verified
    first. The original root-level stale file is then relocated
    into the same quarantine directory and verified again.

    This is intentionally separate from validate_or_quarantine_json,
    whose existing source-preserving behavior remains unchanged.
    """
    source = Path(path)

    if not source.is_file():
        raise ProductionStateQuarantineError(
            f"Cannot quarantine missing file: {source}"
        )

    source_hash = sha256_file(source)

    target = quarantine_snapshot(
        source,
        reason=reason,
        quarantine_root=quarantine_root,
    )

    copied = target / source.name

    if not copied.is_file():
        raise ProductionStateQuarantineError(
            "Quarantine copy is missing"
        )

    if sha256_file(copied) != source_hash:
        raise ProductionStateQuarantineError(
            "Quarantine copy differs from stale source"
        )

    relocated = target / f"relocated_source_{source.name}"

    if relocated.exists():
        raise ProductionStateQuarantineError(
            f"Relocation target already exists: {relocated}"
        )

    source.replace(relocated)

    if source.exists():
        raise ProductionStateQuarantineError(
            f"Stale source still exists after relocation: {source}"
        )

    if not relocated.is_file():
        raise ProductionStateQuarantineError(
            "Relocated stale artifact is missing"
        )

    if sha256_file(relocated) != source_hash:
        raise ProductionStateQuarantineError(
            "Relocated stale artifact differs from original"
        )

    manifest_path = target / "manifest.json"

    manifest = json.loads(
        manifest_path.read_text(encoding="utf-8")
    )

    manifest["source_preserved"] = True
    manifest["source_relocated"] = True
    manifest["relocated_name"] = relocated.name
    manifest["relocated_sha256"] = source_hash

    manifest_path.write_text(
        json.dumps(
            manifest,
            indent=2,
            sort_keys=True,
        ) + "\n",
        encoding="utf-8",
    )

    (target / "manifest.sha256").write_text(
        sha256_file(manifest_path) + "\n",
        encoding="ascii",
    )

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
        age = current - path.stat().st_mtime
        if age >= older_than_seconds:
            stale.append(path)
    return sorted(stale, key=lambda item: item.name)