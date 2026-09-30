# Phase 17 — Security Hardening

Phase 17 hardens the frozen Phase 16 production-paper runtime against secret exposure, unsafe configuration, unsafe persistent paths, overly detailed public diagnostics, and insecure runtime state.

## 20-step checklist

1. Freeze `phase16-complete` and create the Phase 17 branch.
2. Audit the existing security, monitoring, HTTP, persistence, and runtime surfaces.
3. Define the Phase 17 security contract and core security engine.
4. Add environment-secret value redaction.
5. Add recursive secret-safe serialization.
6. Validate production environment settings and HTTPS-only sensitive outbound URLs.
7. Add production DATA_DIR path-containment protection.
8. Audit critical state files for missing, symlink, and world-writable conditions.
9. Scan persistent state for accidental environment-secret exposure.
10. Add safe exception and diagnostic serialization.
11. Add production HTTP security headers.
12. Add minimized public monitoring/status serialization.
13. Add consolidated production security readiness.
14. Add atomic bounded secret-safe security event history.
15. Add production startup security preflight.
16. Audit Phase 17 source for dangerous dynamic execution and embedded secret patterns.
17. Run security failure-injection simulations.
18. Add the read-only Phase 17 security status model.
19. Integrate Phase 17 into `run_bot.py` while preserving Phase 15/16 behavior.
20. Run full regression and safety audits, deploy once to Railway, perform read-only remote acceptance, document the release, and tag `phase17-complete`.

## Permanent safety boundary

- Simulation/paper trading only.
- Existing production paper epoch must not be reset.
- Historical predecessor archive must remain preserved.
- Existing Phase 15 production hardening remains active.
- Existing Phase 16 external monitoring remains active.
- Automatic Champion promotion remains disabled.
- Automatic rollback remains disabled.
- Real-money execution remains disabled.
- No wallet, seed phrase, private-key, or signing integration is added.
- Secrets remain environment-only and must not be persisted.
- Phase 17 must not mutate strategy parameters, Champion state, paper trades, learning evidence, or historical experiment evidence.