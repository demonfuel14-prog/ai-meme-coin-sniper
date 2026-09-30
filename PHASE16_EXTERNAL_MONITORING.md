# Phase 16 â€” External Monitoring Hardening & Incident Detection

Phase 16 extends the frozen Phase 15 Railway production-paper runtime with persistent incident detection and hardened external monitoring. It does not enable real-money execution.

## Completed controls

- Preserved the existing production-paper epoch and Phase 15 safety controls.
- Audited the existing heartbeat, Discord, runtime state, Railway health, and deep readiness interfaces.
- Added Healthchecks start, failure, and log signals while preserving the existing success heartbeat.
- Added bounded timeout/retry behavior for Phase 16 external signals.
- Monitoring diagnostics include deployment, epoch, validation, and simulation identity without persisting the heartbeat URL.
- Added stable incident fingerprints and explicit info/warning/critical severities.
- Added atomic persistent incident state with bounded history.
- Added deduplication, cooldown, occurrence counting, and recovery lifecycle records.
- Added scanner-failure escalation and stale-scanner detection.
- Added graceful-versus-ungraceful restart detection using the Phase 15 shutdown checkpoint.
- Added production-readiness and persistent-storage incident detection.
- Added low-volume-space detection and optional `PHASE16_RSS_WARNING_MB` memory warning support.
- Added Discord incident/recovery notifications and Healthchecks failure/log routing.
- Added a periodic monitoring coordinator and `/phase16/monitoring` read-only status endpoint.
- Added failure-injection tests for open, dedupe, escalation, and recovery behavior.
- Preserved `/health` and `/phase15/health` unchanged as the Railway and Phase 15 readiness surfaces.

## External monitor behavior

The existing `HEARTBEAT_URL` remains a Railway environment secret. Phase 16 never writes it to persistent state, logs, diagnostics, or Git.

For each scheduled scanner run:

1. Phase 16 sends a Healthchecks start signal.
2. The existing scanner executes.
3. On success, the existing heartbeat success signal remains authoritative.
4. On failure, Phase 16 sends a failure signal and records an incident.
5. The periodic poll checks scanner freshness, consecutive failures, storage/readiness, and resource pressure.
6. Repeated incidents are deduplicated and rate-limited by the incident cooldown.
7. Recovery is persisted and surfaced through a recovery notification.

## Safety boundary

- Simulation/paper trading only.
- Existing production paper epoch is not reset.
- Historical predecessor archive remains preserved.
- Automatic Champion promotion remains disabled.
- Automatic rollback remains disabled.
- Real-money execution remains disabled.
- Monitoring code does not mutate paper trades, Champion state, strategy parameters, learning evidence, or experiment history.

## Release model

Steps 1â€“19 are committed and pushed only to the Phase 16 branch. Step 20 runs the full regression and safety audit, fast-forwards `main` once, waits for Railway, verifies the existing paper epoch plus `/phase15/health` and `/phase16/monitoring`, then creates the annotated `phase16-complete` tag.