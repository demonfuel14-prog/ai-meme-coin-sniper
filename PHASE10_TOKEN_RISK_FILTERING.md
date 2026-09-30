# Phase 10 — Token-Risk Filtering

## Status

Phase 10 adds deterministic historical token-risk evidence and a
simulation-only entry risk gate to the Advanced Backtesting system.

## Evidence actually available

The historical dataset currently provides:

- Timestamp
- Token address
- Name
- Symbol
- Price
- Liquidity
- 24-hour volume
- 24-hour buys
- 24-hour sells

Phase 10 only makes risk claims supported by these fields.

## Evidence not currently available

Phase 10 does not fabricate:

- Holder concentration
- Mint authority status
- Freeze authority status
- Honeypot status
- Contract-audit results
- Developer-wallet behavior

Those checks remain explicitly unavailable until a future data pipeline
provides trustworthy evidence for them.

## Risk dimensions

Phase 10 evaluates:

- Historical data integrity
- Liquidity risk
- Buy/sell-flow risk
- Volume-to-liquidity turnover
- Extreme transaction activity

## Risk classifications

Each observation receives:

- PASS
- WARN
- BLOCK

The assessment also preserves individual findings and a bounded risk
score.

## Entry filtering

Risk filtering is applied only when the existing strategy is considering
a new simulated entry.

A risk BLOCK can prevent that historical simulated entry.

Risk filtering does not force exits.

Existing open positions continue through the existing Phase 8
stop-loss/take-profit and execution lifecycle.

## Existing strategy preservation

The existing HistoricalStrategyAdapter remains the underlying strategy.

Phase 10 wraps its entry signal rather than replacing the strategy.

A token must therefore pass both:

1. Existing strategy entry logic.
2. Token-risk entry protection.

## Baseline comparison

Phase 10 can compare:

- Baseline entry attempts
- Risk-filtered entry attempts
- Realized P/L difference
- Ending-equity difference

These are descriptive historical results.

The comparison does not declare a winner or recommendation.

## Scenario testing

Risk thresholds can be evaluated across caller-provided scenarios.

The system does not automatically rank, select, promote or deploy any
scenario.

## Market regimes

Phase 9 market-regime labels can be combined with Phase 10 risk
classifications.

This provides regime-by-risk evidence while preserving the Phase 9
historical regime system.

## Protected validation

Token-risk evidence can be separated using chronological train and
validation boundaries.

No automatic threshold selection occurs from validation results.

## Reproducibility

Risk-filtered backtests support deterministic execution seeds.

Batch results receive:

- SHA-256 fingerprints
- Deterministic batch IDs

## Durable evidence

Stored evidence uses:

- Atomic writes
- Integrity hashes
- Tamper detection
- Read-only status reporting

## Safety boundary

Phase 10:

- Is historical/simulation-only.
- Does not connect a wallet.
- Does not handle private keys or seed phrases.
- Does not place live orders.
- Does not execute real-money transactions.
- Does not promote a Champion.
- Does not roll back a Champion.
- Does not automatically select risk thresholds.
- Does not fabricate unavailable on-chain risk evidence.

## Release

Frozen release tag:

`phase10-complete`

Next roadmap phase:

Phase 11 — Position & Portfolio Risk Engine
