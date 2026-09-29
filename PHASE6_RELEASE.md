# Phase 6 Release — Experiment Database / Experiment Memory

Release tag: `phase6-complete`

Phase 6 baseline entering release: `a7b5f078294acaa116449f8e3aa95a79a109feaa`
Release verification generated: `2026-09-29T23:43:36+00:00`

## Purpose

Phase 6 adds a durable, queryable historical memory for experiments while preserving the existing control-plane safety boundary.

The Experiment Database is a historical read model. It does not become an execution authority and cannot independently accept or reject proposals, promote or roll back the Champion, or execute real-money trades.

## Completed Phase 6 scope

1. Phase 5 baseline frozen and Phase 6 branch created.
2. Existing experiment/history sources audited and database contract defined.
3. Versioned Experiment Database schema designed.
4. SQLite storage foundation implemented.
5. Immutable experiment-record ingestion implemented.
6. Existing experiment history backfilled.
7. Idempotency and duplicate experiment protection implemented.
8. Integrity and provenance fingerprints implemented.
9. Read-only experiment query/search API implemented.
10. Historical configuration lookup and tested-before memory implemented.
11. Champion/Challenger relationship tracking implemented.
12. Proposal → experiment → decision → promotion lifecycle linkage implemented.
13. Rejected/failed experiment memory implemented.
14. Database crash/restart/recovery protection implemented.
15. Reconciliation against immutable authoritative histories implemented.
16. Learning Engine read-only Experiment Database context integrated.
17. Read-only Experiment Database dashboard implemented.
18. Deterministic Experiment Database scenario suite implemented.
19. Cross-process and full-history integration suite implemented.
20. Full regression, safety audit, release documentation, and release freeze completed.

## Frozen historical database

- SHA-256: `396f4e9ad0bd7b2dbb1c9108fdca2af930f1acfba800f1b79db78807beece8f4`
- SQLite integrity check: `ok`
- Foreign-key violations: `0`
- Immutable source records: `5`
- Immutable experiment revisions: `5`
- Unique experiment tests: `2`
- Source kinds: `{"active_challenger_state": 1, "completed_experiment": 2, "experiment_result": 2}`
- Decisions: `{"REJECTED": 5}`

The historical SQLite database is treated as immutable release evidence. Phase 6 read paths must not rewrite it, and recovery/reconciliation behavior remains fail-closed.

## Architecture

### Database contract and storage

Phase 6 defines a versioned SQLite schema and storage foundation for immutable experiment evidence, provenance, fingerprints, and historical relationships.

### Immutable ingestion and backfill

Existing authoritative experiment histories are indexed into immutable database records. Repeated ingestion is idempotent, and conflicting immutable identities fail closed rather than silently rewriting history.

### Historical configuration memory

Read-only APIs answer questions such as:

- Has this configuration been tested before?
- Which experiment revisions used it?
- What happened previously?
- Was the configuration previously rejected?

This historical evidence is advisory only.

### Champion / Challenger relationships

Historical memory can group experiment revisions by Champion and Challenger versions and expose the tests, proposals, decisions, and configuration identities associated with those relationships.

### Lifecycle linkage

Phase 6 links proposal, experiment, decision, and promotion evidence without granting the database authority to perform any of those actions.

Absence of promotion evidence is represented as absence of evidence, not as a failed promotion.

### Negative experiment memory

Rejected tested configurations are retained as historical evidence. Proposal-only negative states remain distinguishable from true tested rejections.

Configuration-level negative memory may span multiple proposal lifecycles while test-level memory preserves its single-proposal invariant.

### Recovery and reconciliation

Database recovery can rebuild historical indexes from authoritative evidence when required, but it does not mutate Champion state.

Reconciliation classifies historical evidence semantically and detects missing, extra, or drifted records without automatic repair.

### Learning Engine integration

The Learning Engine can consume Experiment Database context read-only. Historical memory cannot independently accept or reject a proposal and cannot mutate or promote the Champion.

### Dashboard

The Experiment Database dashboard is informational and read-only.

The `/api/experiment-database` surface is GET-only and exposes database health, historical experiment evidence, configuration memory, negative memory, relationships, and lifecycle summaries without mutation controls.

### Deterministic and cross-process verification

Phase 6 includes deterministic scenario coverage plus fresh-process/full-history integration tests.

Independent Python processes must observe the same frozen historical database view, and the real historical database must remain byte-identical through read-only integration tests.

## Safety contract

The following remain disabled:

- Automatic Champion promotion.
- Unattended promotion.
- Automatic rollback.
- Real-money execution.
- Experiment Database control-plane authority.
- Automatic reconciliation repair.
- Historical-memory proposal acceptance.
- Historical-memory proposal rejection.
- Historical-memory Champion mutation.
- Historical-memory promotion.
- Historical-memory rollback.
- Dashboard database mutation.
- Dashboard Champion mutation.
- Dashboard promotion.
- Dashboard rollback.
- Dashboard real-money execution.

Manual approval and the protected Phase 5 promotion/rollback architecture remain authoritative.

## Release verification

The release process requires:

- clean Phase 6 branch,
- local and remote Step 19 baseline equality,
- frozen historical database SHA equality,
- SQLite integrity and foreign-key checks,
- full project regression before release documentation,
- explicit Phase 6 safety audit,
- GET-only Experiment Database dashboard route verification,
- release documentation as the only Step 20 repository change,
- full project regression again on the release commit,
- zero mutation of historical runtime evidence,
- clean working tree,
- annotated `phase6-complete` tag,
- remote branch equality,
- remote annotated tag object verification,
- remote tag peel to the exact release commit.

## Phase 6 release boundary

Phase 6 provides durable experiment memory.

It does **not** enable autonomous strategy deployment, automatic Champion promotion, automatic rollback, or real-money execution.

Future phases may consume this historical evidence, but the Phase 6 database remains non-authoritative and read-only with respect to control-plane decisions.
