from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping
from urllib.parse import urlsplit, urlunsplit

import requests

from python.production_freshness import evaluate_scanner_freshness
from python.production_identity import build_deployment_identity
from python.production_readiness import build_production_readiness
from python.production_storage_integrity import verify_production_storage
from python.production_telemetry import collect_runtime_telemetry
from python.runtime_monitor import load_runtime_state
from python.storage_paths import DATA_DIR

PHASE16_MONITORING_VERSION = "phase16_monitoring_v1"
PHASE16_STATE_FILENAME = "phase16_monitoring_state.json"
INCIDENT_HISTORY_LIMIT = 250
DEFAULT_NOTIFICATION_COOLDOWN_SECONDS = 900
DEFAULT_DISK_WARNING_RATIO = 0.10
DEFAULT_DISK_CRITICAL_RATIO = 0.05
ALLOWED_SEVERITIES = {"info", "warning", "critical"}
ALLOWED_SIGNALS = {"start", "success", "fail", "log"}


def _utc_now(now: datetime | None = None) -> datetime:
    current = datetime.now(timezone.utc) if now is None else now
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    return current.astimezone(timezone.utc)


def _iso(now: datetime | None = None) -> str:
    return _utc_now(now).isoformat()


def _parse_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(
        prefix=f".{target.name}.",
        suffix=".tmp",
        dir=target.parent,
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, target)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def _load_json(path: Path, default: dict[str, Any]) -> dict[str, Any]:
    target = Path(path)
    if not target.is_file():
        return dict(default)
    value = json.loads(target.read_text(encoding="utf-8-sig"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected JSON object: {target.name}")
    return value


def _signal_url(base_url: str, signal: str) -> str:
    if signal not in ALLOWED_SIGNALS:
        raise ValueError(f"Unsupported monitoring signal: {signal}")
    parts = urlsplit(base_url.strip())
    if parts.scheme not in {"http", "https"} or not parts.netloc:
        raise ValueError("Heartbeat URL must be an absolute HTTP(S) URL")
    path = parts.path.rstrip("/")
    if signal != "success":
        path = f"{path}/{signal}"
    return urlunsplit((parts.scheme, parts.netloc, path, parts.query, parts.fragment))


def _safe_details(details: Mapping[str, Any] | None) -> dict[str, Any]:
    clean: dict[str, Any] = {}
    for key, value in dict(details or {}).items():
        name = str(key)
        if "url" in name.lower() or "secret" in name.lower() or "token" in name.lower():
            continue
        if isinstance(value, (str, int, float, bool)) or value is None:
            clean[name] = value
        else:
            clean[name] = str(value)[:500]
    return clean


def build_monitoring_payload(
    *,
    identity: Mapping[str, Any],
    event: str,
    details: Mapping[str, Any] | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    return {
        "version": PHASE16_MONITORING_VERSION,
        "event": str(event),
        "recorded_at": _iso(now),
        "git_commit": identity.get("git_commit"),
        "git_branch": identity.get("git_branch"),
        "deployment_id": identity.get("deployment_id"),
        "service_name": identity.get("service_name"),
        "environment_name": identity.get("environment_name"),
        "epoch_id": identity.get("epoch_id"),
        "validation_run_id": identity.get("validation_run_id"),
        "simulation_only": True,
        "automatic_champion_promotion_allowed": False,
        "real_money_execution_allowed": False,
        "details": _safe_details(details),
    }


class HealthchecksTransport:
    def __init__(
        self,
        base_url: str,
        *,
        timeout_seconds: float = 5.0,
        attempts: int = 3,
        requester: Callable[..., Any] | None = None,
        sleeper: Callable[[float], None] = time.sleep,
    ):
        self._base_url = str(base_url or "").strip()
        self.timeout_seconds = max(0.1, float(timeout_seconds))
        self.attempts = max(1, int(attempts))
        self._requester = requester or requests.post
        self._sleeper = sleeper

    @property
    def configured(self) -> bool:
        return bool(self._base_url)

    def signal(
        self,
        signal: str,
        payload: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        if signal not in ALLOWED_SIGNALS:
            raise ValueError(f"Unsupported monitoring signal: {signal}")
        if not self.configured:
            return {
                "configured": False,
                "ok": False,
                "signal": signal,
                "attempts": 0,
                "status_code": None,
                "error": "heartbeat_not_configured",
            }
        url = _signal_url(self._base_url, signal)
        body = json.dumps(dict(payload or {}), sort_keys=True)[:8000]
        last_error = None
        status_code = None
        for attempt in range(1, self.attempts + 1):
            try:
                response = self._requester(
                    url,
                    data=body,
                    headers={"Content-Type": "application/json"},
                    timeout=self.timeout_seconds,
                )
                status_code = int(response.status_code)
                response.raise_for_status()
                return {
                    "configured": True,
                    "ok": True,
                    "signal": signal,
                    "attempts": attempt,
                    "status_code": status_code,
                    "error": None,
                }
            except requests.RequestException as exc:
                last_error = type(exc).__name__
                if attempt < self.attempts:
                    self._sleeper(min(2 ** (attempt - 1), 4))
        return {
            "configured": True,
            "ok": False,
            "signal": signal,
            "attempts": self.attempts,
            "status_code": status_code,
            "error": last_error or "request_failed",
        }


def build_monitoring_identity(
    data_dir: Path,
    *,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    identity = build_deployment_identity(data_dir, environ=environ)
    return {
        **identity,
        "phase16_version": PHASE16_MONITORING_VERSION,
        "simulation_only": True,
        "automatic_champion_promotion_allowed": False,
        "real_money_execution_allowed": False,
    }


def incident_fingerprint(kind: str, key: str) -> str:
    raw = f"{kind.strip().lower()}|{key.strip().lower()}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:24]


def build_incident(
    *,
    kind: str,
    key: str,
    severity: str,
    message: str,
    details: Mapping[str, Any] | None = None,
    identity: Mapping[str, Any] | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    normalized_severity = str(severity).lower()
    if normalized_severity not in ALLOWED_SEVERITIES:
        raise ValueError("Invalid incident severity")
    return {
        "incident_id": incident_fingerprint(kind, key),
        "kind": str(kind),
        "key": str(key),
        "severity": normalized_severity,
        "message": str(message),
        "details": _safe_details(details),
        "identity": _safe_details(identity),
        "observed_at": _iso(now),
    }


class IncidentStore:
    def __init__(self, path: Path):
        self.path = Path(path)

    def default_state(self) -> dict[str, Any]:
        return {
            "version": PHASE16_MONITORING_VERSION,
            "identity": None,
            "incidents": {},
            "history": [],
            "last_external_signal": None,
            "last_monitor_poll_at": None,
        }

    def load(self) -> dict[str, Any]:
        state = _load_json(self.path, self.default_state())
        state.setdefault("version", PHASE16_MONITORING_VERSION)
        state.setdefault("identity", None)
        state.setdefault("incidents", {})
        state.setdefault("history", [])
        state.setdefault("last_external_signal", None)
        state.setdefault("last_monitor_poll_at", None)
        if not isinstance(state["incidents"], dict):
            raise ValueError("Phase 16 incidents must be an object")
        if not isinstance(state["history"], list):
            raise ValueError("Phase 16 history must be a list")
        return state

    def save(self, state: dict[str, Any]) -> None:
        state["version"] = PHASE16_MONITORING_VERSION
        state["history"] = list(state.get("history", []))[-INCIDENT_HISTORY_LIMIT:]
        _atomic_write_json(self.path, state)


class IncidentManager:
    def __init__(
        self,
        store: IncidentStore,
        *,
        cooldown_seconds: int = DEFAULT_NOTIFICATION_COOLDOWN_SECONDS,
    ):
        self.store = store
        self.cooldown_seconds = max(0, int(cooldown_seconds))

    def _append_history(
        self,
        state: dict[str, Any],
        event: str,
        incident: Mapping[str, Any],
        now: datetime,
    ) -> None:
        state["history"].append(
            {
                "event": event,
                "recorded_at": _iso(now),
                "incident_id": incident.get("incident_id"),
                "kind": incident.get("kind"),
                "severity": incident.get("severity"),
                "message": incident.get("message"),
            }
        )

    def open(
        self,
        incident: Mapping[str, Any],
        *,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        current = _utc_now(now)
        state = self.store.load()
        incidents = state["incidents"]
        incident_id = str(incident["incident_id"])
        existing = incidents.get(incident_id)
        if existing is None or existing.get("status") == "resolved":
            record = {
                **dict(incident),
                "status": "open",
                "opened_at": _iso(current),
                "updated_at": _iso(current),
                "resolved_at": None,
                "occurrences": 1,
                "notification_count": 1,
                "last_notified_at": _iso(current),
            }
            incidents[incident_id] = record
            self._append_history(state, "opened", record, current)
            self.store.save(state)
            return {"action": "opened", "notify": True, "incident": record}

        existing["updated_at"] = _iso(current)
        existing["occurrences"] = int(existing.get("occurrences", 0)) + 1
        existing["severity"] = incident.get("severity", existing.get("severity"))
        existing["message"] = incident.get("message", existing.get("message"))
        existing["details"] = dict(incident.get("details", {}))
        last_notified = _parse_timestamp(existing.get("last_notified_at"))
        elapsed = None if last_notified is None else (current - last_notified).total_seconds()
        notify = last_notified is None or elapsed >= self.cooldown_seconds
        action = "ongoing"
        if notify:
            existing["notification_count"] = int(existing.get("notification_count", 0)) + 1
            existing["last_notified_at"] = _iso(current)
            action = "renotify"
            self._append_history(state, "renotify", existing, current)
        self.store.save(state)
        return {"action": action, "notify": notify, "incident": existing}

    def resolve(
        self,
        incident_id: str,
        *,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        current = _utc_now(now)
        state = self.store.load()
        record = state["incidents"].get(str(incident_id))
        if record is None or record.get("status") != "open":
            return {"action": "noop", "notify": False, "incident": record}
        record["status"] = "resolved"
        record["resolved_at"] = _iso(current)
        record["updated_at"] = _iso(current)
        self._append_history(state, "recovered", record, current)
        self.store.save(state)
        return {"action": "recovered", "notify": True, "incident": record}

    def record_event(
        self,
        event: str,
        details: Mapping[str, Any] | None = None,
        *,
        now: datetime | None = None,
    ) -> None:
        state = self.store.load()
        state["history"].append(
            {
                "event": str(event),
                "recorded_at": _iso(now),
                "details": _safe_details(details),
            }
        )
        self.store.save(state)


def scanner_failure_incident(
    runtime_state: Mapping[str, Any],
    identity: Mapping[str, Any],
) -> dict[str, Any] | None:
    failures = int(runtime_state.get("consecutive_scan_failures", 0) or 0)
    if failures <= 0:
        return None
    severity = "critical" if failures >= 3 else "warning"
    return build_incident(
        kind="scanner_failure",
        key="scheduled_scanner",
        severity=severity,
        message=f"Scanner has {failures} consecutive failure(s)",
        details={
            "consecutive_scan_failures": failures,
            "last_scan_error": runtime_state.get("last_scan_error"),
        },
        identity=identity,
    )


def stale_scanner_incident(
    runtime_state: Mapping[str, Any],
    identity: Mapping[str, Any],
    *,
    scan_interval_seconds: int,
) -> dict[str, Any] | None:
    freshness = evaluate_scanner_freshness(
        dict(runtime_state),
        scan_interval_seconds=scan_interval_seconds,
    )
    if freshness.get("status") != "STALE":
        return None
    return build_incident(
        kind="scanner_stale",
        key="scheduled_scanner",
        severity="critical",
        message="Scanner progress is stale",
        details=freshness,
        identity=identity,
    )


def storage_incident(
    data_dir: Path,
    identity: Mapping[str, Any],
) -> dict[str, Any] | None:
    try:
        report = verify_production_storage(data_dir, verify_archive=False)
    except Exception as exc:
        return build_incident(
            kind="storage_integrity",
            key="production_storage",
            severity="critical",
            message="Production storage integrity validation failed",
            details={"error_type": type(exc).__name__, "error": str(exc)[:500]},
            identity=identity,
        )
    if report.get("healthy") is True:
        return None
    return build_incident(
        kind="storage_integrity",
        key="production_storage",
        severity="critical",
        message="Production storage reported unhealthy",
        details=report,
        identity=identity,
    )


def readiness_incident(
    data_dir: Path,
    runtime_state: Mapping[str, Any],
    identity: Mapping[str, Any],
    *,
    scan_interval_seconds: int,
) -> dict[str, Any] | None:
    try:
        report = build_production_readiness(
            data_dir=data_dir,
            runtime_state=dict(runtime_state),
            scan_interval_seconds=scan_interval_seconds,
            verify_archive=False,
        )
    except Exception as exc:
        return build_incident(
            kind="production_readiness",
            key="phase15_readiness",
            severity="critical",
            message="Phase 15 production readiness evaluation failed",
            details={"error_type": type(exc).__name__, "error": str(exc)[:500]},
            identity=identity,
        )
    if report.get("ready") is True:
        return None
    return build_incident(
        kind="production_readiness",
        key="phase15_readiness",
        severity="critical",
        message="Phase 15 production readiness is degraded",
        details={
            "status": report.get("status"),
            "freshness": report.get("freshness", {}).get("status"),
            "storage_healthy": report.get("storage", {}).get("healthy"),
        },
        identity=identity,
    )


def resource_incident(
    data_dir: Path,
    identity: Mapping[str, Any],
    *,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any] | None:
    env = dict(os.environ if environ is None else environ)
    telemetry = collect_runtime_telemetry(data_dir)
    total = float(telemetry.get("volume_total_bytes", 0) or 0)
    free = float(telemetry.get("volume_free_bytes", 0) or 0)
    free_ratio = free / total if total else 0.0
    if free_ratio < DEFAULT_DISK_CRITICAL_RATIO:
        return build_incident(
            kind="resource_pressure",
            key="volume_free_space",
            severity="critical",
            message="Production volume free space is critically low",
            details={"free_ratio": round(free_ratio, 6), "free_bytes": int(free)},
            identity=identity,
        )
    if free_ratio < DEFAULT_DISK_WARNING_RATIO:
        return build_incident(
            kind="resource_pressure",
            key="volume_free_space",
            severity="warning",
            message="Production volume free space is low",
            details={"free_ratio": round(free_ratio, 6), "free_bytes": int(free)},
            identity=identity,
        )
    warning_mb = env.get("PHASE16_RSS_WARNING_MB")
    rss = telemetry.get("max_rss_bytes")
    if warning_mb and rss is not None:
        threshold = float(warning_mb) * 1024 * 1024
        if float(rss) >= threshold:
            return build_incident(
                kind="resource_pressure",
                key="process_rss",
                severity="warning",
                message="Process memory exceeded the configured Phase 16 warning threshold",
                details={"max_rss_bytes": int(rss), "warning_mb": float(warning_mb)},
                identity=identity,
            )
    return None


def restart_incident(
    *,
    previous_identity: Mapping[str, Any] | None,
    current_identity: Mapping[str, Any],
    data_dir: Path,
) -> dict[str, Any] | None:
    if not previous_identity:
        return None
    previous_deployment = previous_identity.get("deployment_id")
    current_deployment = current_identity.get("deployment_id")
    if not previous_deployment or previous_deployment == current_deployment:
        return None
    checkpoint_path = Path(data_dir) / "production_shutdown_checkpoint.json"
    checkpoint: dict[str, Any] = {}
    if checkpoint_path.is_file():
        try:
            checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            checkpoint = {}
    checkpoint_identity = checkpoint.get("identity") if isinstance(checkpoint, dict) else {}
    graceful = (
        isinstance(checkpoint_identity, dict)
        and checkpoint_identity.get("deployment_id") == previous_deployment
    )
    if graceful:
        return None
    return build_incident(
        kind="runtime_restart",
        key="ungraceful_restart",
        severity="warning",
        message="Runtime deployment changed without a matching graceful shutdown checkpoint",
        details={
            "previous_deployment_id": previous_deployment,
            "current_deployment_id": current_deployment,
        },
        identity=current_identity,
    )


class NotificationRouter:
    def __init__(
        self,
        transport: HealthchecksTransport,
        discord_sender: Callable[[str], Any] | None,
    ):
        self.transport = transport
        self.discord_sender = discord_sender

    def _discord(self, message: str) -> bool:
        if self.discord_sender is None:
            return False
        try:
            self.discord_sender(message)
            return True
        except Exception:
            return False

    def opened(
        self,
        incident: Mapping[str, Any],
        payload: Mapping[str, Any],
    ) -> dict[str, Any]:
        severity = str(incident.get("severity", "warning")).upper()
        message = (
            f"PHASE 16 {severity} INCIDENT\n"
            f"{incident.get('kind')}: {incident.get('message')}\n"
            f"Incident: {incident.get('incident_id')}\n"
            "Simulation-only monitoring alert."
        )
        discord_ok = self._discord(message)
        # Healthchecks represents runtime liveness. Internal readiness, storage,\n        # or resource incidents must not mark a live scanner DOWN. They remain\n        # visible through Discord and Healthchecks log events. scan_failure()\n        # still sends /fail explicitly for real scanner execution failures.\n        external = self.transport.signal("log", payload)
        return {"discord_sent": discord_ok, "external": external}

    def recovered(
        self,
        incident: Mapping[str, Any],
        payload: Mapping[str, Any],
    ) -> dict[str, Any]:
        message = (
            "PHASE 16 INCIDENT RECOVERED\n"
            f"{incident.get('kind')}: {incident.get('message')}\n"
            f"Incident: {incident.get('incident_id')}\n"
            "Simulation-only monitoring recovery."
        )
        discord_ok = self._discord(message)
        external = self.transport.signal("log", payload)
        return {"discord_sent": discord_ok, "external": external}


class Phase16Monitor:
    KNOWN_INCIDENTS = {
        "scanner_failure": incident_fingerprint("scanner_failure", "scheduled_scanner"),
        "scanner_stale": incident_fingerprint("scanner_stale", "scheduled_scanner"),
        "storage_integrity": incident_fingerprint("storage_integrity", "production_storage"),
        "production_readiness": incident_fingerprint("production_readiness", "phase15_readiness"),
        "volume_free_space": incident_fingerprint("resource_pressure", "volume_free_space"),
        "process_rss": incident_fingerprint("resource_pressure", "process_rss"),
        "ungraceful_restart": incident_fingerprint("runtime_restart", "ungraceful_restart"),
    }

    def __init__(
        self,
        *,
        data_dir: Path,
        heartbeat_url: str,
        scan_interval_seconds: int,
        discord_sender: Callable[[str], Any] | None = None,
        environ: Mapping[str, str] | None = None,
        transport: HealthchecksTransport | None = None,
        cooldown_seconds: int = DEFAULT_NOTIFICATION_COOLDOWN_SECONDS,
    ):
        self.data_dir = Path(data_dir)
        self.scan_interval_seconds = int(scan_interval_seconds)
        self.environ = dict(os.environ if environ is None else environ)
        self.identity = build_monitoring_identity(self.data_dir, environ=self.environ)
        self.store = IncidentStore(self.data_dir / PHASE16_STATE_FILENAME)
        self.manager = IncidentManager(self.store, cooldown_seconds=cooldown_seconds)
        self.transport = transport or HealthchecksTransport(heartbeat_url)
        self.router = NotificationRouter(self.transport, discord_sender)

    def _payload(
        self,
        event: str,
        details: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        return build_monitoring_payload(
            identity=self.identity,
            event=event,
            details=details,
        )

    def _open(self, incident: Mapping[str, Any]) -> dict[str, Any]:
        result = self.manager.open(incident)
        if result.get("notify"):
            self.router.opened(
                result["incident"],
                self._payload(
                    "incident_open",
                    {
                        "incident_id": incident.get("incident_id"),
                        "kind": incident.get("kind"),
                        "severity": incident.get("severity"),
                    },
                ),
            )
        return result

    def _resolve(self, incident_id: str) -> dict[str, Any]:
        result = self.manager.resolve(incident_id)
        if result.get("notify") and result.get("incident"):
            incident = result["incident"]
            self.router.recovered(
                incident,
                self._payload(
                    "incident_recovered",
                    {
                        "incident_id": incident.get("incident_id"),
                        "kind": incident.get("kind"),
                    },
                ),
            )
        return result

    def startup(self) -> dict[str, Any]:
        state = self.store.load()
        previous_identity = state.get("identity")
        restart = restart_incident(
            previous_identity=previous_identity,
            current_identity=self.identity,
            data_dir=self.data_dir,
        )
        state["identity"] = self.identity
        state["history"].append(
            {
                "event": "runtime_start",
                "recorded_at": _iso(),
                "details": {
                    "deployment_id": self.identity.get("deployment_id"),
                    "git_commit": self.identity.get("git_commit"),
                    "epoch_id": self.identity.get("epoch_id"),
                },
            }
        )
        self.store.save(state)
        if restart is not None:
            self._open(restart)
        else:
            self._resolve(self.KNOWN_INCIDENTS["ungraceful_restart"])
        self.transport.signal("log", self._payload("runtime_start"))
        return self.poll()

    def scan_started(self) -> dict[str, Any]:
        result = self.transport.signal("start", self._payload("scan_start"))
        self._record_signal(result)
        return result

    def scan_success(self) -> dict[str, Any]:
        self._resolve(self.KNOWN_INCIDENTS["scanner_failure"])
        self._resolve(self.KNOWN_INCIDENTS["scanner_stale"])
        self.manager.record_event("scan_success")
        return self.poll()

    def scan_failure(self, error: Any) -> dict[str, Any]:
        runtime_state = load_runtime_state()
        incident = scanner_failure_incident(runtime_state, self.identity)
        if incident is None:
            incident = build_incident(
                kind="scanner_failure",
                key="scheduled_scanner",
                severity="warning",
                message="Scanner execution failed",
                details={"error": str(error)[:500]},
                identity=self.identity,
            )
        opened = self._open(incident)
        signal = self.transport.signal(
            "fail",
            self._payload(
                "scan_failure",
                {
                    "error": str(error)[:500],
                    "incident_id": incident.get("incident_id"),
                },
            ),
        )
        self._record_signal(signal)
        return {"incident": opened, "external": signal}

    def _record_signal(self, result: Mapping[str, Any]) -> None:
        state = self.store.load()
        state["last_external_signal"] = {
            "recorded_at": _iso(),
            "configured": bool(result.get("configured")),
            "ok": bool(result.get("ok")),
            "signal": result.get("signal"),
            "attempts": result.get("attempts"),
            "status_code": result.get("status_code"),
            "error": result.get("error"),
        }
        self.store.save(state)

    def poll(self) -> dict[str, Any]:
        runtime_state = load_runtime_state()
        specs = {
            "scanner_failure": scanner_failure_incident(runtime_state, self.identity),
            "scanner_stale": stale_scanner_incident(
                runtime_state,
                self.identity,
                scan_interval_seconds=self.scan_interval_seconds,
            ),
            "storage_integrity": storage_incident(self.data_dir, self.identity),
            "production_readiness": readiness_incident(
                self.data_dir,
                runtime_state,
                self.identity,
                scan_interval_seconds=self.scan_interval_seconds,
            ),
            "resource_pressure": resource_incident(
                self.data_dir,
                self.identity,
                environ=self.environ,
            ),
        }
        active_ids: set[str] = set()
        for incident in specs.values():
            if incident is None:
                continue
            active_ids.add(str(incident["incident_id"]))
            self._open(incident)
        for name in (
            "scanner_failure",
            "scanner_stale",
            "storage_integrity",
            "production_readiness",
            "volume_free_space",
            "process_rss",
        ):
            incident_id = self.KNOWN_INCIDENTS[name]
            if incident_id not in active_ids:
                self._resolve(incident_id)
        state = self.store.load()
        state["last_monitor_poll_at"] = _iso()
        state["identity"] = self.identity
        self.store.save(state)
        return self.status()

    def status(self) -> dict[str, Any]:
        state = self.store.load()
        open_incidents = [
            incident
            for incident in state.get("incidents", {}).values()
            if incident.get("status") == "open"
        ]
        critical = [item for item in open_incidents if item.get("severity") == "critical"]
        warning = [item for item in open_incidents if item.get("severity") == "warning"]
        return {
            "version": PHASE16_MONITORING_VERSION,
            "ready": self.transport.configured and not critical,
            "status": "healthy" if self.transport.configured and not critical else "degraded",
            "external_monitoring_configured": self.transport.configured,
            "open_incident_count": len(open_incidents),
            "critical_incident_count": len(critical),
            "warning_incident_count": len(warning),
            "open_incidents": open_incidents,
            "last_external_signal": state.get("last_external_signal"),
            "last_monitor_poll_at": state.get("last_monitor_poll_at"),
            "identity": self.identity,
            "simulation_only": True,
            "automatic_champion_promotion_allowed": False,
            "real_money_execution_allowed": False,
        }


_MONITOR: Phase16Monitor | None = None


def _is_production(environ: Mapping[str, str] | None = None) -> bool:
    env = os.environ if environ is None else environ
    return env.get("RAILWAY_ENVIRONMENT_NAME") == "production"


def initialize_phase16_monitoring(
    *,
    heartbeat_url: str,
    scan_interval_seconds: int,
    discord_sender: Callable[[str], Any] | None = None,
) -> dict[str, Any]:
    global _MONITOR
    if not _is_production():
        return {
            "version": PHASE16_MONITORING_VERSION,
            "initialized": False,
            "production": False,
            "simulation_only": True,
        }
    if _MONITOR is None:
        _MONITOR = Phase16Monitor(
            data_dir=DATA_DIR,
            heartbeat_url=heartbeat_url,
            scan_interval_seconds=scan_interval_seconds,
            discord_sender=discord_sender,
        )
        status = _MONITOR.startup()
    else:
        status = _MONITOR.status()
    return {"initialized": True, **status}


def phase16_scan_started() -> dict[str, Any] | None:
    return None if _MONITOR is None else _MONITOR.scan_started()


def phase16_scan_success() -> dict[str, Any] | None:
    return None if _MONITOR is None else _MONITOR.scan_success()


def phase16_scan_failure(error: Any) -> dict[str, Any] | None:
    return None if _MONITOR is None else _MONITOR.scan_failure(error)


def phase16_poll() -> dict[str, Any] | None:
    return None if _MONITOR is None else _MONITOR.poll()


def phase16_status() -> dict[str, Any]:
    if _MONITOR is None:
        return {
            "version": PHASE16_MONITORING_VERSION,
            "ready": False,
            "status": "not_initialized",
            "external_monitoring_configured": False,
            "open_incident_count": 0,
            "critical_incident_count": 0,
            "warning_incident_count": 0,
            "open_incidents": [],
            "simulation_only": True,
            "automatic_champion_promotion_allowed": False,
            "real_money_execution_allowed": False,
        }
    return _MONITOR.status()


def phase16_startup_failure(
    *,
    heartbeat_url: str,
    error: Any,
    discord_sender: Callable[[str], Any] | None = None,
) -> dict[str, Any]:
    transport = HealthchecksTransport(heartbeat_url)
    identity = build_monitoring_identity(DATA_DIR)
    payload = build_monitoring_payload(
        identity=identity,
        event="startup_failure",
        details={"error_type": type(error).__name__, "error": str(error)[:500]},
    )
    external = transport.signal("fail", payload)
    discord_sent = False
    if discord_sender is not None:
        try:
            discord_sender(
                "PHASE 16 CRITICAL STARTUP INCIDENT\n"
                f"{type(error).__name__}: {str(error)[:500]}\n"
                "Production-paper runtime did not pass startup hardening."
            )
            discord_sent = True
        except Exception:
            discord_sent = False
    return {
        "external": external,
        "discord_sent": discord_sent,
        "simulation_only": True,
        "automatic_champion_promotion_allowed": False,
        "real_money_execution_allowed": False,
    }