"""Production-paper epoch archival and integrity verification.

Phase 15 safety rules:
- simulation only;
- no wallet or live-order authority;
- Railway rollover writer must already be stopped;
- archive before initialization;
- preserve exact source bytes;
- detect concurrent source modification;
- refuse archive overwrite.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
from typing import Any

from python.production_paper_epoch_contract import (
    PRODUCTION_PAPER_ACTIVE_FILENAME,
    PRODUCTION_PAPER_ARCHIVE_DIRECTORY,
    ProductionPaperArchiveEvidence,
    validate_archive_evidence,
)


ARCHIVE_ENGINE_VERSION = "production_paper_archive_v1"
ARCHIVE_MANIFEST_FILENAME = "manifest.json"
ARCHIVE_MANIFEST_HASH_FILENAME = "manifest.sha256"

COORDINATED_EPOCH_FILES = (
    "paper_trade_history.json",
    "simulated_execution_history.jsonl",
    "champion_challenger_history.json",
    "champion_challenger_shadow_history.json",
    "challenger_test_state.json",
    "strategy_proposal_history.json",
    "experiment_history.json",
    "daily_limit_state.json",
    "runtime_state.json",
    "scanner_state.json",
)

_EPOCH_ID_RE = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$"
)


@dataclass(frozen=True)
class FileFingerprint:
    filename: str
    size_bytes: int
    sha256: str


def sha256_file(path: Path) -> str:
    """Return SHA-256 for a file without altering it."""

    digest = hashlib.sha256()

    with Path(path).open("rb") as handle:
        for chunk in iter(
            lambda: handle.read(1024 * 1024),
            b"",
        ):
            digest.update(chunk)

    return digest.hexdigest()


def fingerprint_file(path: Path) -> FileFingerprint:
    """Fingerprint one regular file."""

    path = Path(path)

    if not path.is_file():
        raise FileNotFoundError(
            f"Required archive source missing: {path}"
        )

    return FileFingerprint(
        filename=path.name,
        size_bytes=path.stat().st_size,
        sha256=sha256_file(path),
    )


def validate_epoch_id(epoch_id: str) -> str:
    """Reject unsafe or path-like epoch identifiers."""

    if not isinstance(epoch_id, str):
        raise ValueError("epoch_id must be a string")

    if not _EPOCH_ID_RE.fullmatch(epoch_id):
        raise ValueError(
            "epoch_id contains unsafe characters"
        )

    return epoch_id


def _utc_now() -> str:
    return datetime.now(
        timezone.utc
    ).isoformat()


def _archive_root(data_dir: Path) -> Path:
    return (
        Path(data_dir)
        / Path(PRODUCTION_PAPER_ARCHIVE_DIRECTORY)
    )


def _archive_directory(
    data_dir: Path,
    epoch_id: str,
) -> Path:
    validate_epoch_id(epoch_id)

    return _archive_root(data_dir) / epoch_id


def _manifest_bytes(
    manifest: dict[str, Any],
) -> bytes:
    return (
        json.dumps(
            manifest,
            indent=2,
            sort_keys=True,
        )
        + "\n"
    ).encode("utf-8")


def _load_manifest(
    archive_dir: Path,
) -> dict[str, Any]:
    path = Path(archive_dir) / ARCHIVE_MANIFEST_FILENAME

    if not path.is_file():
        raise FileNotFoundError(
            "Archive manifest is missing"
        )

    data = json.loads(
        path.read_text(encoding="utf-8")
    )

    if not isinstance(data, dict):
        raise ValueError(
            "Archive manifest must be an object"
        )

    return data


def _verify_manifest_hash(
    archive_dir: Path,
) -> str:
    archive_dir = Path(archive_dir)

    manifest_path = (
        archive_dir
        / ARCHIVE_MANIFEST_FILENAME
    )

    hash_path = (
        archive_dir
        / ARCHIVE_MANIFEST_HASH_FILENAME
    )

    if not hash_path.is_file():
        raise FileNotFoundError(
            "Archive manifest hash is missing"
        )

    expected = hash_path.read_text(
        encoding="utf-8"
    ).strip()

    if not re.fullmatch(
        r"[0-9a-f]{64}",
        expected,
    ):
        raise ValueError(
            "Archive manifest hash is invalid"
        )

    actual = sha256_file(manifest_path)

    if actual != expected:
        raise ValueError(
            "Archive manifest SHA-256 mismatch"
        )

    return actual


def verify_epoch_archive(
    archive_dir: Path,
) -> dict[str, Any]:
    """Verify manifest plus every archived file."""

    archive_dir = Path(archive_dir)

    _verify_manifest_hash(archive_dir)

    manifest = _load_manifest(archive_dir)

    if (
        manifest.get("archive_engine_version")
        != ARCHIVE_ENGINE_VERSION
    ):
        raise ValueError(
            "Unsupported archive engine version"
        )

    epoch_id = manifest.get("epoch_id")
    validate_epoch_id(epoch_id)

    entries = manifest.get("files")

    if not isinstance(entries, list):
        raise ValueError(
            "Archive manifest files must be a list"
        )

    names = [
        entry.get("filename")
        for entry in entries
        if isinstance(entry, dict)
    ]

    if tuple(names) != COORDINATED_EPOCH_FILES:
        raise ValueError(
            "Archive manifest does not contain "
            "the exact coordinated epoch file set"
        )

    for entry in entries:
        filename = entry["filename"]
        expected_size = entry.get("size_bytes")
        expected_hash = entry.get("sha256")

        archived_path = archive_dir / filename

        if not archived_path.is_file():
            raise FileNotFoundError(
                f"Archived file missing: {filename}"
            )

        actual_size = archived_path.stat().st_size
        actual_hash = sha256_file(archived_path)

        if actual_size != expected_size:
            raise ValueError(
                f"Archive size mismatch: {filename}"
            )

        if actual_hash != expected_hash:
            raise ValueError(
                f"Archive SHA-256 mismatch: {filename}"
            )

    return manifest


def archive_production_epoch(
    *,
    data_dir: Path,
    epoch_id: str,
    writer_stopped: bool,
    code_revision: str | None = None,
    archived_at: str | None = None,
) -> Path:
    """Create an immutable coordinated epoch archive.

    The caller must explicitly confirm that the production
    writer has been stopped. Source files are fingerprinted
    before and after copying so concurrent modification causes
    the operation to fail closed.
    """

    if writer_stopped is not True:
        raise RuntimeError(
            "Production writer must be stopped "
            "before archival"
        )

    epoch_id = validate_epoch_id(epoch_id)
    data_dir = Path(data_dir)

    if not data_dir.is_dir():
        raise FileNotFoundError(
            f"Data directory missing: {data_dir}"
        )

    # Validate every source before creating archive output.
    source_paths = []

    for filename in COORDINATED_EPOCH_FILES:
        path = data_dir / filename

        if not path.is_file():
            raise FileNotFoundError(
                f"Required archive source missing: "
                f"{filename}"
            )

        source_paths.append(path)

    root = _archive_root(data_dir)
    final_dir = _archive_directory(
        data_dir,
        epoch_id,
    )

    temp_dir = root / f".{epoch_id}.tmp"

    if final_dir.exists():
        raise FileExistsError(
            f"Archive already exists: {final_dir}"
        )

    if temp_dir.exists():
        raise FileExistsError(
            f"Temporary archive already exists: "
            f"{temp_dir}"
        )

    root.mkdir(
        parents=True,
        exist_ok=True,
    )

    temp_dir.mkdir()

    entries: list[dict[str, Any]] = []

    try:
        for source in source_paths:
            before = fingerprint_file(source)

            destination = temp_dir / source.name

            shutil.copyfile(
                source,
                destination,
            )

            after = fingerprint_file(source)
            archived = fingerprint_file(destination)

            if (
                before.size_bytes
                != after.size_bytes
                or before.sha256
                != after.sha256
            ):
                raise RuntimeError(
                    "Source changed during archival: "
                    f"{source.name}"
                )

            if (
                before.size_bytes
                != archived.size_bytes
                or before.sha256
                != archived.sha256
            ):
                raise RuntimeError(
                    "Archive verification failed: "
                    f"{source.name}"
                )

            entries.append({
                "filename": source.name,
                "size_bytes": before.size_bytes,
                "sha256": before.sha256,
            })

        manifest = {
            "archive_engine_version": (
                ARCHIVE_ENGINE_VERSION
            ),
            "epoch_id": epoch_id,
            "archived_at": (
                archived_at
                if archived_at is not None
                else _utc_now()
            ),
            "code_revision": code_revision,
            "source_file_count": len(
                COORDINATED_EPOCH_FILES
            ),
            "files": entries,
        }

        manifest_path = (
            temp_dir
            / ARCHIVE_MANIFEST_FILENAME
        )

        manifest_path.write_bytes(
            _manifest_bytes(manifest)
        )

        manifest_hash = sha256_file(
            manifest_path
        )

        (
            temp_dir
            / ARCHIVE_MANIFEST_HASH_FILENAME
        ).write_text(
            manifest_hash + "\n",
            encoding="utf-8",
        )

        # Verify while still temporary.
        verify_epoch_archive(temp_dir)

        # Atomic directory publication on the same filesystem.
        os.replace(
            temp_dir,
            final_dir,
        )

        # Verify again after publication.
        verify_epoch_archive(final_dir)

        return final_dir

    except Exception:
        if temp_dir.exists():
            shutil.rmtree(
                temp_dir,
                ignore_errors=True,
            )

        raise


def build_paper_archive_evidence(
    archive_dir: Path,
) -> ProductionPaperArchiveEvidence:
    """Build Step 3 paper-history evidence from an archive."""

    archive_dir = Path(archive_dir)
    manifest = verify_epoch_archive(
        archive_dir
    )

    paper_entry = next(
        (
            entry
            for entry in manifest["files"]
            if entry["filename"]
            == PRODUCTION_PAPER_ACTIVE_FILENAME
        ),
        None,
    )

    if paper_entry is None:
        raise ValueError(
            "Paper history is missing from archive"
        )

    relative_path = (
        Path(PRODUCTION_PAPER_ARCHIVE_DIRECTORY)
        / manifest["epoch_id"]
        / PRODUCTION_PAPER_ACTIVE_FILENAME
    ).as_posix()

    evidence = ProductionPaperArchiveEvidence(
        source_filename=(
            PRODUCTION_PAPER_ACTIVE_FILENAME
        ),
        archive_relative_path=relative_path,
        source_sha256=paper_entry["sha256"],
        archive_sha256=paper_entry["sha256"],
        source_size_bytes=paper_entry[
            "size_bytes"
        ],
        archive_size_bytes=paper_entry[
            "size_bytes"
        ],
    )

    validate_archive_evidence(evidence)

    return evidence
