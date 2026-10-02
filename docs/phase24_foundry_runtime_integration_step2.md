# Phase 24 Foundry Runtime Integration - Step 2

## Persistent evidence cursor and research checkpoint

This step introduces a durable checkpoint contract for the autonomous
Strategy Foundry research pipeline.

The checkpoint is research-only. It has no production trading authority,
Champion mutation authority, wallet authority, or real-money execution
authority.

## Core rules

1. Historical ingestion remains the canonical evidence source.
2. Every research pass reconstructs from the complete canonical evidence view.
3. The evidence cursor never filters evidence before Opportunity reconstruction.
4. Evidence IDs are persisted only as an idempotency cursor.
5. Each canonical Opportunity plus its correlated evidence bundle receives a
   deterministic fingerprint.
6. An unchanged Opportunity fingerprint is not processed twice.
7. New correlated evidence changes the fingerprint and requeues that
   Opportunity exactly once.
8. Checkpoint writes are atomic.
9. Stale batches cannot overwrite a newer checkpoint.
10. Recommitting an already committed batch is an exact no-op.
11. Corrupt checkpoints fail closed.
12. Atomic-write scratch files do not use .tmp, .partial, or .pending suffixes.

## Runtime boundary

Step 2 does not connect this checkpoint to the live Foundry worker yet.
That integration is performed in a later runtime-integration step after
the evidence-to-candidate evaluation path is tested in isolation.

No push, deployment, Railway restart, paper reset, Champion change,
wallet integration, or real-money execution is authorized by Step 2.