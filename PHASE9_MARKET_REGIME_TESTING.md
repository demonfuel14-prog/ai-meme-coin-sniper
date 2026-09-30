# Phase 9 — Market-Regime Testing

## Status

Phase 9 adds deterministic historical market-regime evidence to the
Phase 8 Advanced Backtesting system.

## Regime dimensions

Phase 9 evaluates four independent historical dimensions:

- Volatility
- Trend
- Liquidity
- Activity

## Volatility regimes

- INSUFFICIENT
- LOW
- NORMAL
- HIGH

## Trend regimes

- INSUFFICIENT
- BEARISH
- SIDEWAYS
- BULLISH

## Liquidity regimes

- INSUFFICIENT
- THIN
- NORMAL
- DEEP

## Activity regimes

- INSUFFICIENT
- QUIET
- NORMAL
- ELEVATED

## Look-ahead protection

A regime snapshot may only use observations that occurred before the
observation being classified.

The current observation is not included in its own rolling regime
features.

Future observations cannot alter previously calculated regime features.

Historical regime evidence therefore remains chronological and past-only.

## Backtesting integration

Phase 9 does not change the Phase 8 trading strategy.

The Phase 8 engine continues to determine:

- Entries
- Exits
- Position sizing
- Execution simulation
- Fees
- Slippage
- Liquidity effects
- Latency
- Transaction failures
- Partial fills
- Portfolio accounting

Phase 9 records deterministic execution evidence and reconstructs closed
trade lifecycles using the same Phase 8 position-accounting functions.

Each completed simulated trade can therefore be attributed to its
historical entry and exit regimes without using regime labels to decide
whether the trade occurs.

## Regime performance evidence

Phase 9 can measure:

- Trade count
- Wins
- Losses
- Win rate
- Realized P/L
- Average P/L
- Average return
- Gross profit
- Gross loss
- Profit factor
- Closed-trade drawdown

These statistics are descriptive historical evidence.

They do not automatically select a strategy or regime.

## Regime transitions

Phase 9 records:

- Observation-to-observation regime transitions
- Trade entry-regime to exit-regime transitions

Transitions remain token-local.

## Stress testing

Execution stress can be evaluated while preserving the original
historical regime classification.

This prevents an artificial execution-liquidity stress scenario from
silently rewriting the historical regime evidence used to label the
observation.

## Protected validation

Train and validation evidence use chronological boundaries.

Trades are attributed according to entry timestamp.

The system does not automatically select, rank, promote or deploy
parameters based on validation results.

## Reproducibility

Regime experiments support deterministic seed ensembles.

Batch evidence receives a SHA-256 fingerprint and deterministic batch ID.

Stored evidence is written atomically and integrity checked.

Tampered evidence fails closed.

## Safety boundary

Phase 9:

- Does not connect a wallet.
- Does not handle private keys or seed phrases.
- Does not execute real-money transactions.
- Does not place live orders.
- Does not promote a Champion.
- Does not roll back a Champion.
- Does not automatically select strategy parameters.
- Does not automatically alter trading behavior from regime labels.
- Treats historical datasets as read-only evidence.

## Release

The frozen Phase 9 release tag is:

`phase9-complete`

The next roadmap phase is:

Phase 10 — Token-Risk Filtering
