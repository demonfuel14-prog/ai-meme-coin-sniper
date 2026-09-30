# Phase 8 — Advanced Backtesting

## Status

Phase 8 implements a deterministic, simulation-only advanced historical
backtesting system on top of the Phase 7 Historical Data Pipeline.

## Architecture

The Phase 8 pipeline is:

Historical Dataset
→ Read-Only Historical Consumer
→ Chronological Replay
→ Strategy Signal Evaluation
→ Position Sizing
→ Simulated Execution
→ Position Lifecycle
→ Portfolio Accounting
→ Exit Policy
→ Performance Metrics
→ Stress / Parameter Evaluation
→ Protected Train / Validation
→ Seeded Batch Evidence
→ Durable Verified Results

## Core capabilities

- Versioned advanced-backtest contract.
- Validated backtest configuration.
- Strict chronological replay.
- Multi-token chronological replay.
- Historical observations remain read-only.
- Existing strategy scoring is reused.
- Existing execution simulator is reused.
- Deterministic execution seeds.
- Trading fees are included.
- Network fees are included.
- Slippage is included.
- Liquidity constraints are included.
- Execution latency is included.
- Transaction failures are included.
- Partial fills are included.
- Original position cost basis is preserved.
- Partial-exit accounting preserves lifecycle cost basis.
- Cash, position and equity accounting are isolated from paper/live state.
- Stop-loss and take-profit boundaries are configurable.
- Capital constraints and fee reserves are enforced.
- Return, win-rate, profit-factor and expectancy metrics are available.
- Closed-trade drawdown and equity curves are available.
- Execution stress scenarios are deterministic.
- Parameter variation generates evidence without selecting a winner.
- Train and validation periods are chronologically isolated.
- Observation leakage is rejected.
- Seed ensembles produce deterministic SHA-256 fingerprints.
- Backtest evidence is stored atomically.
- Stored evidence is integrity checked.
- Tampering fails closed.
- Stored evidence can be independently verified across processes.
- Status inspection is read-only.

## Parameter contract

Phase 8 uses the existing validated strategy parameter registry.

Current canonical defaults:

- score_threshold: 65
- stop_loss_pct: 7.5
- take_profit_pct: 20.0

Backtesting may evaluate alternate valid parameter sets, but Phase 8 does
not automatically choose, recommend, promote or deploy those parameters.

## Historical-data boundary

Phase 8 consumes historical evidence read-only.

It does not alter Phase 7 historical datasets.

Missing required historical features fail closed rather than being
fabricated.

## Safety boundary

Phase 8 has no wallet authority.

Phase 8 has no real-money execution authority.

Phase 8 has no Champion promotion authority.

Phase 8 has no Champion rollback authority.

Phase 8 has no automatic strategy-selection authority.

Phase 8 results are research and simulation evidence only.

## Release

The frozen release tag for this phase is:

`phase8-complete`

The next roadmap phase is Phase 9 — Market-Regime Testing.
