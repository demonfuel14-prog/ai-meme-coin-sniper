# Phase 16 â€” External Monitoring Hardening & Incident Detection

Phase 16 extends the frozen Phase 15 production-paper runtime with external monitoring and incident lifecycle controls. It does not enable real-money execution or automatic Champion mutation.

## 20-step checklist

1. Freeze and verify `phase15-complete`; create the Phase 16 branch.
2. Audit existing heartbeat, Discord, runtime-health, and Railway monitoring interfaces.
3. Define the Phase 16 monitoring contract and core incident engine.
4. Harden Healthchecks transport with start/failure/log signals, timeout, retry, and secret-safe results.
5. Attach deployment, epoch, validation, and simulation identity to monitoring diagnostics.
6. Add incident severity and stable fingerprinting.
7. Add atomic persistent incident state and bounded history.
8. Add incident deduplication, cooldown, and occurrence counting.
9. Add incident recovery lifecycle and recovery records.
10. Detect scanner execution failures and consecutive failure escalation.
11. Detect stale scanner progress using the Phase 15 freshness model.
12. Detect graceful versus ungraceful runtime restarts.
13. Detect startup/readiness and persistent-storage integrity failures.
14. Detect low-volume-space and optional high-memory resource conditions.
15. Route opened/repeated/recovered incidents to Discord and Healthchecks without leaking the heartbeat URL.
16. Add the Phase 16 monitoring coordinator and periodic poll model.
17. Add a read-only Phase 16 monitoring status/readiness API model.
18. Run failure-injection simulations for scanner, stale, storage, resource, restart, dedupe, and recovery behavior.
19. Integrate Phase 16 monitoring into `run_bot.py` while preserving Phase 15 startup safety and the existing paper epoch.
20. Run the full regression/safety audit, deploy once to Railway, verify the existing epoch and monitoring endpoint, document the release, and tag `phase16-complete`.

## Safety boundary

- Simulation/paper trading only.
- Existing production paper epoch must not be reset.
- Existing historical archive must remain preserved.
- Automatic Champion promotion remains disabled.
- Automatic rollback remains disabled.
- Real-money execution remains disabled.
- Heartbeat URLs remain environment secrets and are never persisted in Phase 16 state.
- Monitoring failures must not mutate paper trades, Champion state, learning evidence, or historical experiment evidence.