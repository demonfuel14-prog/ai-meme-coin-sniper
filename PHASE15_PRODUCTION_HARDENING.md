# Phase 15 — Production Infrastructure Hardening & Validation

Phase 15 hardens the existing Railway-hosted paper/simulation runtime. It does not enable real-money execution.

## Completed controls

- Verified fresh Railway paper epoch with a $1,000 starting balance and preserved predecessor archive.
- Corrupt/stale active-state evidence quarantine snapshots with SHA-256 manifests.
- Single-runtime lock protection.
- SIGTERM/SIGINT shutdown checkpointing.
- Fail-closed production startup preflight.
- Deep production health/readiness model.
- Scanner freshness monitoring.
- Runtime, memory, volume, and evidence-size telemetry.
- Persistent-storage and predecessor-archive integrity checks.
- Deployment/epoch identity reporting.
- Read-only restart/recovery soak verification.
- `/phase15/health` deep readiness endpoint while `/health` remains the Railway deployment health endpoint.
- Dashboard Champion/Challenger win-rate formatting accepts both ratio and percentage representations without displaying impossible values above 100%.
- Phase 5 dashboard explicitly labels the unpersisted canonical store as `COMPATIBILITY DEFAULTS` rather than implying the runtime Champion is absent.
- Portfolio accounting reconciliation verifies cash + marked open value = portfolio value and portfolio value - starting balance = total P/L.
- The one-time Step 8 rollover request is retired after the verified epoch transition.
- The Step 8 startup epoch-context loader remains active so restarts recover the existing epoch and validation namespace without initiating another rollover.
- Durable rollover state, epoch lineage, predecessor archive, and historical evidence remain preserved under `/data`.

## Safety boundary

- Simulation/paper trading only.
- Real-money execution disabled.
- Automatic Champion promotion disabled.
- Automatic rollback disabled.
- Champion mutation is never performed by Phase 15 infrastructure.
- Historical experiment, learning, Challenger, and predecessor paper evidence remains preserved.

## Railway deployment model

Steps 9–19 were committed and pushed only to the Phase 15 branch.

Step 20 performs the complete repository regression and release audit before fast-forwarding `main` once. Railway is then verified against the existing production-paper epoch and deep readiness endpoint before the annotated `phase15-complete` release tag is created.

The completed one-time rollover request is not included in the final deployment. The durable rollover state and epoch lineage remain authoritative for the already-completed transition.