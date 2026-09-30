from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping
from urllib.parse import urlsplit

from python.production_identity import build_deployment_identity
from python.storage_paths import DATA_DIR


PHASE17_SECURITY_VERSION = "phase17_security_v1"
PHASE17_STATE_FILENAME = "phase17_security_state.json"
SECURITY_HISTORY_LIMIT = 200

SENSITIVE_KEY_PARTS = (
    "secret",
    "token",
    "password",
    "passwd",
    "private_key",
    "seed_phrase",
    "webhook",
    "heartbeat_url",
    "api_key",
    "apikey",
    "authorization",
)

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store, max-age=0",
    "Pragma": "no-cache",
    "Permissions-Policy": (
        "camera=(), microphone=(), geolocation=()"
    ),
}

CRITICAL_STATE_FILES = (
    "paper_trade_history.json",
    "production_paper_epoch.json",
    "production_paper_rollover_state.json",
    "phase16_monitoring_state.json",
)


def _utc_now(now: datetime | None = None) -> datetime:
    value = datetime.now(timezone.utc) if now is None else now

    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)


def _iso(now: datetime | None = None) -> str:
    return _utc_now(now).isoformat()


def _atomic_write_json(
    path: Path,
    payload: dict[str, Any],
) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)

    fd, temp_name = tempfile.mkstemp(
        prefix=f".{target.name}.",
        suffix=".tmp",
        dir=target.parent,
    )

    try:
        with os.fdopen(
            fd,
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
            temp_name,
            target,
        )

    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def _is_sensitive_key(key: Any) -> bool:
    normalized = (
        str(key)
        .strip()
        .lower()
        .replace("-", "_")
    )

    return any(
        part in normalized
        for part in SENSITIVE_KEY_PARTS
    )


def secret_values(
    environ: Mapping[str, str] | None = None,
) -> list[str]:
    env = os.environ if environ is None else environ
    values: list[str] = []

    for key, value in env.items():
        if not _is_sensitive_key(key):
            continue

        text = str(value or "").strip()

        if len(text) >= 12:
            values.append(text)

    return sorted(
        set(values),
        key=len,
        reverse=True,
    )


def redact_text(
    value: Any,
    *,
    environ: Mapping[str, str] | None = None,
) -> str:
    text = str(value)

    for secret in secret_values(environ):
        text = text.replace(
            secret,
            "[REDACTED]",
        )

    text = re.sub(
        r"(?i)(bearer\s+)[A-Za-z0-9._~+/=-]{8,}",
        r"\1[REDACTED]",
        text,
    )

    text = re.sub(
        r"(?i)(https://[^\s/]+/)(?:api/)?webhooks?/[^\s]+",
        r"\1[REDACTED]",
        text,
    )

    return text[:2000]


def sanitize_value(
    value: Any,
    *,
    environ: Mapping[str, str] | None = None,
    depth: int = 0,
) -> Any:
    if depth > 6:
        return "[TRUNCATED]"

    if isinstance(value, Mapping):
        clean: dict[str, Any] = {}

        for key, item in value.items():
            name = str(key)

            if _is_sensitive_key(name):
                clean[name] = "[REDACTED]"
            else:
                clean[name] = sanitize_value(
                    item,
                    environ=environ,
                    depth=depth + 1,
                )

        return clean

    if isinstance(value, (list, tuple, set)):
        return [
            sanitize_value(
                item,
                environ=environ,
                depth=depth + 1,
            )
            for item in list(value)[:100]
        ]

    if isinstance(value, str):
        return redact_text(
            value,
            environ=environ,
        )

    if (
        isinstance(value, (int, float, bool))
        or value is None
    ):
        return value

    return redact_text(
        repr(value),
        environ=environ,
    )


def safe_error_summary(
    error: Any,
    *,
    environ: Mapping[str, str] | None = None,
) -> dict[str, str]:
    return {
        "error_type": type(error).__name__,
        "error": redact_text(
            str(error),
            environ=environ,
        ),
    }


def validate_outbound_url(
    name: str,
    value: str,
    *,
    required: bool = False,
) -> dict[str, Any]:
    text = str(value or "").strip()

    if not text:
        if required:
            raise ValueError(
                f"{name} is required"
            )

        return {
            "name": name,
            "configured": False,
            "secure": True,
            "scheme": None,
            "host": None,
        }

    parts = urlsplit(text)

    if (
        parts.scheme.lower() != "https"
        or not parts.netloc
    ):
        raise ValueError(
            f"{name} must use an absolute HTTPS URL"
        )

    return {
        "name": name,
        "configured": True,
        "secure": True,
        "scheme": "https",
        "host": parts.hostname,
    }


def validate_production_environment(
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    env = dict(
        os.environ
        if environ is None
        else environ
    )

    production = (
        env.get("RAILWAY_ENVIRONMENT_NAME")
        == "production"
    )

    issues: list[str] = []

    debug_values = {
        "FLASK_DEBUG": env.get(
            "FLASK_DEBUG",
            "",
        ),
        "PYTHONINSPECT": env.get(
            "PYTHONINSPECT",
            "",
        ),
    }

    for key, value in debug_values.items():
        if (
            str(value)
            .strip()
            .lower()
            in {"1", "true", "yes", "on"}
        ):
            issues.append(
                f"{key}_enabled"
            )

    heartbeat = validate_outbound_url(
        "HEARTBEAT_URL",
        env.get(
            "HEARTBEAT_URL",
            "",
        ),
        required=production,
    )

    for key, value in env.items():
        upper = key.upper()

        if (
            "WEBHOOK" in upper
            and str(value or "").strip()
        ):
            try:
                validate_outbound_url(
                    key,
                    value,
                )
            except ValueError:
                issues.append(
                    f"{key}_not_https"
                )

    if (
        production
        and env.get("RAILWAY_GIT_BRANCH")
        not in {None, "", "main"}
    ):
        issues.append(
            "production_branch_not_main"
        )

    return {
        "production": production,
        "secure": not issues,
        "issues": issues,
        "heartbeat_configured": heartbeat["configured"],
        "heartbeat_https": heartbeat["secure"],
        "debug_disabled": not any(
            item.endswith("_enabled")
            for item in issues
        ),
        "simulation_only": True,
        "automatic_champion_promotion_allowed": False,
        "real_money_execution_allowed": False,
    }


def contained_path(
    data_dir: Path,
    candidate: Path | str,
) -> Path:
    root = Path(data_dir).resolve()
    raw = Path(candidate)

    target = (
        raw
        if raw.is_absolute()
        else root / raw
    )

    resolved = target.resolve(
        strict=False
    )

    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ValueError(
            "Path escapes production DATA_DIR"
        ) from exc

    return resolved


def audit_critical_files(
    data_dir: Path,
) -> dict[str, Any]:
    root = Path(data_dir).resolve()
    findings: list[dict[str, Any]] = []

    for name in CRITICAL_STATE_FILES:
        raw = root / name

        if raw.is_symlink():
            findings.append(
                {
                    "file": name,
                    "status": "symlink",
                    "secure": False,
                }
            )
            continue

        path = contained_path(
            root,
            raw,
        )

        if not path.exists():
            findings.append(
                {
                    "file": name,
                    "status": "missing",
                    "secure": False,
                }
            )
            continue

        mode = stat.S_IMODE(
            path.stat().st_mode
        )

        # POSIX mode bits carry real world-write semantics on
        # Linux/Railway. Windows st_mode permission bits do not map
        # cleanly to NTFS ACLs, so S_IWOTH would create a false failure.
        world_writable = bool(
            os.name != "nt"
            and mode & stat.S_IWOTH
        )

        findings.append(
            {
                "file": name,
                "status": (
                    "world_writable"
                    if world_writable
                    else "ok"
                ),
                "secure": not world_writable,
                "world_writable": world_writable,
            }
        )

    return {
        "secure": all(
            item["secure"]
            for item in findings
        ),
        "files": findings,
    }


def scan_persistent_secret_exposure(
    data_dir: Path,
    *,
    environ: Mapping[str, str] | None = None,
    max_file_bytes: int = 2_000_000,
) -> dict[str, Any]:
    root = Path(data_dir).resolve()
    secrets = secret_values(environ)
    matches: list[dict[str, Any]] = []
    scanned = 0

    if (
        not root.is_dir()
        or not secrets
    ):
        return {
            "secure": True,
            "scanned_files": 0,
            "secret_value_count": len(secrets),
            "matches": [],
        }

    for path in root.rglob("*"):
        if (
            not path.is_file()
            or path.is_symlink()
        ):
            continue

        if path.suffix.lower() not in {
            ".json",
            ".txt",
            ".log",
            ".md",
        }:
            continue

        try:
            resolved = contained_path(
                root,
                path,
            )

            if (
                resolved.stat().st_size
                > max_file_bytes
            ):
                continue

            text = resolved.read_text(
                encoding="utf-8-sig",
                errors="replace",
            )

        except OSError:
            continue

        scanned += 1

        for index, secret in enumerate(
            secrets
        ):
            if secret in text:
                matches.append(
                    {
                        "file": str(
                            resolved.relative_to(
                                root
                            )
                        ),
                        "secret_fingerprint": (
                            hashlib.sha256(
                                secret.encode(
                                    "utf-8"
                                )
                            )
                            .hexdigest()[:12]
                        ),
                        "secret_index": index,
                    }
                )

    return {
        "secure": not matches,
        "scanned_files": scanned,
        "secret_value_count": len(secrets),
        "matches": matches,
    }


def apply_security_headers(
    response: Any,
) -> Any:
    for name, value in SECURITY_HEADERS.items():
        response.headers[name] = value

    return response


def public_phase16_status(
    report: Mapping[str, Any],
) -> dict[str, Any]:
    return {
        "ready": bool(
            report.get("ready")
        ),
        "status": report.get(
            "status"
        ),
        "external_monitoring_configured": bool(
            report.get(
                "external_monitoring_configured"
            )
        ),
        "open_incident_count": int(
            report.get(
                "open_incident_count",
                0,
            )
            or 0
        ),
        "critical_incident_count": int(
            report.get(
                "critical_incident_count",
                0,
            )
            or 0
        ),
        "warning_incident_count": int(
            report.get(
                "warning_incident_count",
                0,
            )
            or 0
        ),
        "simulation_only": True,
        "automatic_champion_promotion_allowed": False,
        "real_money_execution_allowed": False,
    }


def public_security_status(
    report: Mapping[str, Any],
) -> dict[str, Any]:
    return {
        "version": PHASE17_SECURITY_VERSION,
        "ready": bool(
            report.get("ready")
        ),
        "status": report.get(
            "status",
            "unknown",
        ),
        "environment_secure": bool(
            report.get(
                "environment_secure"
            )
        ),
        "critical_files_secure": bool(
            report.get(
                "critical_files_secure"
            )
        ),
        "persistent_secret_scan_secure": bool(
            report.get(
                "persistent_secret_scan_secure"
            )
        ),
        "security_headers_enabled": True,
        "simulation_only": True,
        "automatic_champion_promotion_allowed": False,
        "real_money_execution_allowed": False,
    }


class SecurityJournal:
    def __init__(
        self,
        path: Path,
    ):
        self.path = Path(path)

    def load(self) -> dict[str, Any]:
        if not self.path.is_file():
            return {
                "version": PHASE17_SECURITY_VERSION,
                "history": [],
                "last_readiness": None,
            }

        value = json.loads(
            self.path.read_text(
                encoding="utf-8-sig"
            )
        )

        if not isinstance(
            value,
            dict,
        ):
            raise ValueError(
                "Phase 17 security state must be a JSON object"
            )

        value.setdefault(
            "version",
            PHASE17_SECURITY_VERSION,
        )
        value.setdefault(
            "history",
            [],
        )
        value.setdefault(
            "last_readiness",
            None,
        )

        return value

    def record(
        self,
        event: str,
        details: Mapping[str, Any] | None = None,
        *,
        environ: Mapping[str, str] | None = None,
    ) -> None:
        state = self.load()

        state["history"].append(
            {
                "event": str(event),
                "recorded_at": _iso(),
                "details": sanitize_value(
                    dict(details or {}),
                    environ=environ,
                ),
            }
        )

        state["history"] = (
            state["history"][
                -SECURITY_HISTORY_LIMIT:
            ]
        )

        _atomic_write_json(
            self.path,
            state,
        )

    def set_readiness(
        self,
        readiness: Mapping[str, Any],
        *,
        environ: Mapping[str, str] | None = None,
    ) -> None:
        state = self.load()

        state["last_readiness"] = (
            sanitize_value(
                dict(readiness),
                environ=environ,
            )
        )

        _atomic_write_json(
            self.path,
            state,
        )


def build_security_identity(
    data_dir: Path,
    *,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    identity = build_deployment_identity(
        data_dir,
        environ=environ,
    )

    return {
        "git_commit": identity.get(
            "git_commit"
        ),
        "git_branch": identity.get(
            "git_branch"
        ),
        "deployment_id": identity.get(
            "deployment_id"
        ),
        "epoch_id": identity.get(
            "epoch_id"
        ),
        "validation_run_id": identity.get(
            "validation_run_id"
        ),
        "simulation_only": True,
        "automatic_champion_promotion_allowed": False,
        "real_money_execution_allowed": False,
    }


def build_security_readiness(
    data_dir: Path,
    *,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    env = dict(
        os.environ
        if environ is None
        else environ
    )

    environment = validate_production_environment(
        env
    )

    files = audit_critical_files(
        data_dir
    )

    secrets = scan_persistent_secret_exposure(
        data_dir,
        environ=env,
    )

    ready = bool(
        environment["secure"]
        and files["secure"]
        and secrets["secure"]
    )

    return {
        "version": PHASE17_SECURITY_VERSION,
        "ready": ready,
        "status": (
            "secure"
            if ready
            else "degraded"
        ),
        "environment_secure": environment["secure"],
        "critical_files_secure": files["secure"],
        "persistent_secret_scan_secure": secrets["secure"],
        "environment": environment,
        "critical_files": files,
        "persistent_secret_scan": secrets,
        "identity": build_security_identity(
            data_dir,
            environ=env,
        ),
        "simulation_only": True,
        "automatic_champion_promotion_allowed": False,
        "real_money_execution_allowed": False,
    }


_SECURITY_STATUS: dict[str, Any] | None = None


def initialize_phase17_security(
    *,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    global _SECURITY_STATUS

    env = dict(
        os.environ
        if environ is None
        else environ
    )

    if (
        env.get(
            "RAILWAY_ENVIRONMENT_NAME"
        )
        != "production"
    ):
        _SECURITY_STATUS = {
            "version": PHASE17_SECURITY_VERSION,
            "ready": True,
            "status": "non_production",
            "environment_secure": True,
            "critical_files_secure": True,
            "persistent_secret_scan_secure": True,
            "simulation_only": True,
            "automatic_champion_promotion_allowed": False,
            "real_money_execution_allowed": False,
        }

        return dict(
            _SECURITY_STATUS
        )

    report = build_security_readiness(
        DATA_DIR,
        environ=env,
    )

    journal = SecurityJournal(
        Path(DATA_DIR)
        / PHASE17_STATE_FILENAME
    )

    journal.record(
        "security_preflight",
        public_security_status(
            report
        ),
        environ=env,
    )

    journal.set_readiness(
        public_security_status(
            report
        ),
        environ=env,
    )

    _SECURITY_STATUS = report

    if not report["ready"]:
        raise RuntimeError(
            "Phase 17 production security preflight failed"
        )

    return dict(report)


def phase17_status() -> dict[str, Any]:
    if _SECURITY_STATUS is None:
        return {
            "version": PHASE17_SECURITY_VERSION,
            "ready": False,
            "status": "not_initialized",
            "environment_secure": False,
            "critical_files_secure": False,
            "persistent_secret_scan_secure": False,
            "security_headers_enabled": True,
            "simulation_only": True,
            "automatic_champion_promotion_allowed": False,
            "real_money_execution_allowed": False,
        }

    return public_security_status(
        _SECURITY_STATUS
    )