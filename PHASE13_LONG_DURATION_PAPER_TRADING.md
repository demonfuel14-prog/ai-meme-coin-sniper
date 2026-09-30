# Phase 13 - Long-Duration Paper Trading

## Status

Phase 13 is complete.

Release tag:

`phase13-complete`

## Purpose

Phase 13 adds deterministic long-duration paper-soak
infrastructure for evaluating simulated trading behavior over
extended replay horizons.

Phase 13 remains historical and simulation-only.

## Completed Work

1. Phase 12 release freeze and Phase 13 branch.
2. Portfolio, stress, and failure interface audit.
3. Long-duration paper-soak safety contract.
4. Validated soak configuration.
5. Immutable evidence models.
6. Deterministic window planning.
7. Checkpoint and source-integrity validation.
8. Stateful soak execution.
9. Interruption and deterministic resume.
10. Long-run health metrics.
11. Incident evidence.
12. Long-duration invariant checks.
13. Portfolio-risk boundary monitoring.
14. Bounded evidence retention.
15. Accelerated multi-cycle soak testing.
16. Seed ensemble reproducibility.
17. SHA-256 run fingerprints and drift detection.
18. Deterministic batch evidence.
19. Durable evidence storage and read-only status.
20. Full regression, behavior audit, safety audit, and release.

## Reliability Properties

Long-duration simulations preserve deterministic ordering,
checkpoint state, source fingerprints, health evidence,
accounting invariants, bounded evidence retention, and
reproducible batch fingerprints.

Checkpoint resume validates the original source fingerprint and
fails closed when source data changes.

Evidence storage is atomic, integrity-checked, fsynced, and
refuses to silently overwrite different evidence.

Evidence status inspection is read-only.

## Safety Boundary

Phase 13 does not grant authority for:

- real-money execution
- wallet connection
- transaction signing
- transaction sending
- live order submission
- leverage
- borrowing
- short selling
- automatic Champion promotion
- automatic Champion rollback
- automatic strategy or risk parameter selection

Historical evaluation and simulated paper execution remain
available for research and testing.

## Architecture

Existing portfolio accounting remains authoritative.

Existing execution simulation remains authoritative.

Phase 10 token-risk filtering remains available.

Phase 11 position and portfolio risk controls remain available.

Phase 12 stress and failure testing remains available.

Phase 13 adds long-duration orchestration and evidence without
adding live execution authority.

## Release Verification

The final release requires:

- Phase 13 targeted tests passing
- full project regression passing
- deterministic behavior audit passing
- invariant audit passing
- simulation-only safety contract passing
- AST live-authority audit passing
- durable evidence audit passing
- clean working tree
- local and remote branch alignment
- annotated `phase13-complete` release tag

## Next Phase

Phase 14 - Statistical Evaluation

Phase 14 can evaluate the historical, stress, portfolio-risk,
and long-duration evidence produced by earlier phases while
remaining simulation-only.
