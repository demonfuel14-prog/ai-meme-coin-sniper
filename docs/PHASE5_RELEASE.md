# Phase 5 — Champion Promotion Control Plane

## Status

Phase 5 is complete at the implementation level.

The release introduces a protected Champion promotion and rollback
control plane for the paper/simulation system.

Phase 5 does **not** enable real-money execution, automatic Champion
promotion, unattended promotion, or automatic rollback.

The `phase5-complete` Git tag is created only after the final release
commit has passed all regression and safety verification.

## Safety Contract

The Phase 5 control plane preserves these invariants:

- Automatic Champion promotion is disabled.
- Unattended Champion promotion is disabled.
- Real-money execution is disabled.
- Automatic rollback is disabled.
- Rollback requires explicit manual approval.
- Challenger experiments cannot directly mutate the canonical Champion.
- Accepted Challenger experiments require the protected promotion path.
- Promotion and rollback operations use compare-and-swap protection.
- Persisted control-plane state is validated and fails closed on
  integrity errors.
- Dashboard Champion/promotion/rollback information is read-only.

## Canonical Champion

Phase 5 establishes a canonical persisted Champion configuration.

The canonical record contains:

- Champion version
- Champion parameters
- parameter fingerprint
- integrity-validated configuration state

Champion replacement is protected by compare-and-swap checks so a
promotion or rollback cannot silently overwrite an unexpected Champion.

## Manual Promotion

An accepted Challenger does not automatically become Champion.

Promotion requires:

1. a completed and accepted Challenger experiment,
2. a matching accepted proposal,
3. an explicit manual promotion request,
4. revalidation of the experiment and proposal,
5. verification that the canonical Champion has not become stale,
6. deterministic generation of the next Champion version,
7. a durable pre-promotion rollback snapshot,
8. a protected atomic Champion replacement,
9. immutable promotion audit history,
10. reconciliation of experiment and proposal state.

A normal transition is deterministic. For example:

`strategy_14 -> strategy_14_candidate -> strategy_15`

## Promotion Idempotency

Repeating an already-completed promotion request does not promote the
Champion again.

The control plane verifies the persisted Champion, audit record,
request identity, and transaction state and returns an idempotent replay
when they agree.

Conflicting or ambiguous state fails closed.

## Promotion Crash Recovery

Promotion uses durable recovery state.

The recovery model covers interruption around the Champion commit and
promotion audit boundary.

If the Champion was already committed before interruption, restart
recovery proves the persisted state and completes the missing control
plane records without performing a second Champion mutation.

Recovery never automatically selects a different Champion and never
enables automatic rollback.

## Stale Champion Protection

Promotion is rejected when the current canonical Champion no longer
matches the baseline Champion against which the Challenger experiment
was evaluated.

This prevents an old experiment from overwriting a newer Champion.

Pending proposals and active Challenger experiments tied to an obsolete
Champion baseline are reconciled as stale where appropriate.

## Rollback Snapshots

Before Champion promotion commits, Phase 5 persists an immutable
rollback snapshot containing the source and target Champion states.

The snapshot is integrity protected and append-only.

Creating a snapshot does not itself authorize or execute rollback.

## Protected Manual Rollback

Rollback requires explicit manual approval.

The rollback request is bound to the immutable snapshot created for the
promotion.

Before restoring the previous Champion, the control plane verifies that
the current Champion still matches the snapshotted promoted target.

Champion restoration uses compare-and-swap protection.

Rollback also provides:

- immutable hash-linked rollback audit history,
- durable recovery state,
- idempotent completed-request replay,
- post-commit restart recovery,
- fail-closed handling of ambiguous or tampered state.

Automatic rollback remains disabled.

## Simulation Runtime Integration

The paper/simulation runtime resolves its active Champion from the
canonical Champion configuration.

After promotion, a fresh runtime process loads the promoted Champion.

After manual rollback, a fresh runtime process loads the restored
Champion.

The runtime resolver is read-only and exposes no Champion mutation API.

Legacy static configuration is used only as a fallback when canonical
Champion state has not yet been initialized. Invalid canonical state
fails closed rather than silently falling back.

## Dashboard

The dashboard exposes read-only Phase 5 control-plane information,
including:

- canonical Champion version,
- canonical Champion parameters,
- parameter fingerprint,
- promotion history summary,
- promotion recovery status,
- rollback snapshot availability,
- rollback history summary,
- automatic-promotion safety state,
- automatic-rollback safety state,
- manual-rollback approval requirement,
- real-money execution safety state.

No dashboard promotion endpoint was added.

No dashboard rollback endpoint was added.

No dashboard Champion mutation path was added.

## Deterministic Scenario Coverage

Phase 5 deterministic tests cover:

- successful manual promotion,
- deterministic Champion version transitions,
- promotion audit persistence,
- pre-promotion rollback snapshots,
- promotion replay and idempotency,
- stale-Champion rejection,
- post-commit promotion crash recovery,
- successful manual rollback,
- rollback audit persistence,
- rollback replay and idempotency,
- post-commit rollback crash recovery,
- rollback snapshot tamper detection,
- rollback audit tamper detection,
- explicit manual rollback approval.

## Fresh-Process Restart Coverage

Phase 5 also tests the control plane across real Python process
boundaries.

The restart integration verifies:

1. promotion in one process,
2. canonical Champion reload in a fresh process,
3. idempotent promotion replay after restart,
4. promotion crash recovery after restart,
5. manual rollback,
6. rollback crash recovery after restart,
7. idempotent rollback replay after restart,
8. runtime reload of the restored Champion.

This verifies that correctness does not depend on in-memory Python state.

## Phase 5 Components

Major Phase 5 components include:

- `python/champion_config_store.py`
- `python/champion_promotion_contract.py`
- `python/promotion_request.py`
- `python/promotion_revalidation.py`
- `python/promotion_staleness.py`
- `python/champion_promotion_transaction.py`
- `python/promotion_audit.py`
- `python/promotion_idempotency.py`
- `python/promotion_recovery.py`
- `python/proposal_staleness.py`
- `python/experiment_staleness.py`
- `python/champion_versioning.py`
- `python/rollback_snapshot.py`
- `python/manual_rollback.py`
- `python/rollback_audit.py`
- `python/champion_runtime.py`
- `python/champion_dashboard_status.py`

Integration coverage includes:

- `tests/test_phase5_promotion_rollback_scenarios.py`
- `tests/test_phase5_promotion_restart_integration.py`

## Release Boundary

Phase 5 ends with a manually controlled, restart-safe, auditable
Champion lifecycle for the paper/simulation environment.

The release boundary intentionally does not include:

- automatic Champion promotion,
- unattended Champion mutation,
- automatic rollback,
- real-money execution.

Any future phase that changes one of those boundaries must treat it as a
new safety-sensitive capability rather than an implicit extension of
Phase 5.
