# Phase 15 Production Hardening Interface Audit

## Purpose

Phase 15 hardens the existing Railway-hosted 24/7 paper/simulation
runtime.

This phase remains simulation-only.

## Production Target

The production-paper environment is the Railway deployment.

Its persistent data directory is:

`/data`

The main production paper account is:

`/data/paper_trade_history.json`

The local Visual Studio/repository paper account is a separate
development environment and is not the Phase 15 reset target.

## Railway Audit Snapshot

Snapshot time:

`2026-09-30T03:24:25.0556433Z`

Railway paper-account state at this snapshot:

- configured starting balance: $1000
- current virtual balance: $74.6775985834139
- open simulated positions: 0
- closed simulated trades: 1376

SHA-256 fingerprint:

`5e1bf3d4ff2cf1db23dea9c6d5d15fa1e7d7eec224e7981a3e139948c7c00f61`

The balance is expected to continue changing while the existing
24/7 Railway worker remains active.

## Environment Separation

Phase 15 recognizes two separate paper environments:

### Local Development Environment

The repository/Visual Studio environment uses its locally resolved
data directory.

This environment must not be reset as part of the Railway
forward-paper rollover.

### Railway Production-Paper Environment

Railway uses its persistent `/data` storage.

This is the account that will begin the new forward-paper epoch.

The intended fresh simulated starting balance is:

`,000.00`

## Critical Runtime Rule

The Railway paper file must not be replaced while the existing
24/7 worker may still be holding the previous PaperTrader state
in memory.

Otherwise the old process could persist its in-memory state after
the reset and overwrite the newly initialized account.

Therefore the production rollover requires a controlled maintenance
sequence.

## Required Railway Rollover Sequence

1. Verify the intended Railway deployment.
2. Prevent the Railway worker from continuing to write paper state.
3. Read the final pre-rollover paper state.
4. Archive the complete pre-rollover paper history.
5. Calculate its SHA-256 fingerprint.
6. Verify the archived bytes match the final source bytes.
7. Preserve the archive instead of deleting the old evidence.
8. Initialize a new paper account at exactly $1,000 simulated USD.
9. Start with zero open positions.
10. Start with zero closed trades in the new forward epoch.
11. Start with zero realized forward-epoch P/L.
12. Preserve unrelated learning and experiment evidence.
13. Restart the Railway paper runtime.
14. Verify the runtime loaded the new account.
15. Verify the dashboard reports the new epoch.
16. Verify subsequent writes belong to the new account.

## Evidence Preservation

The existing Railway account contains substantial development evidence.

The archive must preserve the entire old paper history before the active
production-paper file is initialized for the new epoch.

The archive operation must fail closed if integrity verification fails.

The rollover must not globally clear `/data`.

In particular, unrelated evidence such as Challenger histories,
experiment histories, execution histories, scanner evidence, and other
persistent records must not be deleted merely to reset the main paper
account.

## Learning Boundary

The existing learning system reads the main paper history through the
shared storage-path abstraction.

The old development account and the new forward-validation account must
therefore have an explicit epoch boundary.

Historical development evidence must remain available as preserved
evidence without being silently mixed into the new account's forward
performance totals.

## Monitoring Boundary

The existing Railway runtime already includes health and external
heartbeat infrastructure.

Phase 15 will harden the runtime.

Phase 16 will harden external monitoring and incident detection.

The existing heartbeat system should be extended rather than replaced
with a duplicate monitoring system.

## Safety Boundary

Phase 15 remains:

- simulation only
- paper trading only
- no wallet authority
- no private-key handling
- no seed-phrase handling
- no real-money execution
- no live order authority
- no leverage
- no borrowing
- no short selling
- no automatic Champion promotion
- no automatic Champion rollback
- no automatic deployment based on profitability

## Step 2 Conclusion

The correct Phase 15 reset target is the Railway persistent paper
account, not the local Visual Studio development account.

No reset will occur until archive integrity and runtime-write protection
are implemented and verified.
