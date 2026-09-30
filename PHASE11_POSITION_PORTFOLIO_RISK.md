# Phase 11 — Position & Portfolio Risk Engine

## Status

Phase 11 adds deterministic historical position and portfolio risk
controls to the Advanced Backtesting system.

## Existing accounting preserved

The existing BacktestPortfolio remains responsible for:

- Cash
- Open positions
- Realized P/L
- Closed-position accounting
- Mark-to-market equity

Phase 11 does not replace the existing accounting model.

## Risk dimensions

Phase 11 evaluates:

- Single-position concentration
- Gross portfolio exposure
- Minimum cash reserve
- Stop-loss-based loss budget
- Portfolio drawdown

## Default historical risk configuration

Default Phase 11 settings are:

- Maximum single position: 20% of portfolio equity
- Maximum gross exposure: 60% of portfolio equity
- Minimum cash reserve: 20% of portfolio equity
- Maximum loss budget: 2% of portfolio equity
- Maximum portfolio drawdown: 15%

These are simulation parameters and are not automatically selected or
deployed.

## Entry decisions

The Portfolio Risk Manager produces:

- ALLOW
- CAP
- BLOCK

ALLOW preserves the proposed simulated position size.

CAP reduces the proposed simulated position size.

BLOCK prevents the new simulated entry.

## Single-position concentration

A new simulated position cannot exceed the configured percentage of
current mark-to-market portfolio equity.

## Gross portfolio exposure

The sum of marked open-position value is constrained by the configured
gross-exposure percentage.

No leverage or borrowing is introduced.

## Minimum cash reserve

New simulated entries cannot consume cash that must remain available
under the configured minimum cash-reserve requirement.

## Stop-loss loss budget

Position notional is capped so that the configured stop-loss distance
does not imply more than the configured percentage of portfolio equity
at risk.

This is historical simulation evidence and does not guarantee actual
execution losses.

## Portfolio drawdown

The risk manager tracks peak historical simulated equity.

When drawdown reaches the configured maximum, new simulated entries are
blocked.

Existing open positions continue through the existing exit lifecycle.

## Existing exit lifecycle preserved

Phase 11 does not replace:

- Stop-loss exits
- Take-profit exits
- Execution simulation
- Partial fills
- Failure simulation
- Fee/slippage modeling
- Position cost-basis accounting

## Phase 10 integration

The Phase 10 token-risk filter remains active in the combined
risk-managed backtest.

A simulated entry therefore must pass:

1. Existing strategy logic.
2. Phase 10 token-risk filtering.
3. Phase 11 position/portfolio risk controls.

## Baseline comparison

Phase 11 can compare the Phase 10 token-risk baseline against the
combined Phase 10 + Phase 11 risk-managed simulation.

Evidence includes differences in:

- Entry attempts
- Realized P/L
- Ending equity

The system does not declare a winner or recommendation.

## Stress testing

Phase 11 supports caller-provided historical scenarios for:

- Single-position limits
- Gross-exposure limits
- Cash-reserve limits
- Loss-budget limits
- Drawdown thresholds

No scenario is automatically selected.

## Market-regime evidence

Phase 9 market-regime classifications can be combined with Phase 11
portfolio-risk decisions.

This provides descriptive regime-by-risk evidence.

## Reproducibility

Risk-managed backtests support deterministic execution seeds.

Batch evidence receives:

- SHA-256 fingerprints
- Deterministic batch IDs

## Durable evidence

Stored Phase 11 evidence uses:

- Atomic writes
- Integrity hashes
- Tamper detection
- Read-only status reporting

## Safety boundary

Phase 11:

- Is historical/simulation-only.
- Is long-only.
- Does not introduce leverage.
- Does not introduce borrowing.
- Does not introduce short selling.
- Does not connect a wallet.
- Does not handle private keys or seed phrases.
- Does not place live orders.
- Does not execute real-money transactions.
- Does not promote a Champion.
- Does not roll back a Champion.
- Does not automatically select portfolio-risk parameters.

## Release

Frozen release tag:

`phase11-complete`

Next roadmap phase:

Phase 12 — Stress & Failure Testing
