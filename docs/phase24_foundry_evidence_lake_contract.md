# Phase 24 Autonomous Strategy Foundry

## Historical Evidence Lake Contract v1

The Foundry separates underlying market evidence from the many strategy
decisions and simulations derived from that evidence.

## One-opportunity rule

One token observed during one canonical market-opportunity window represents
one underlying market opportunity.

If 64, 384, 10,000, or more Foundry strategies evaluate that same opportunity,
the system may record thousands of strategy decisions, but all of those
decisions remain linked to one `opportunity_id`.

They do not become thousands of independent market observations.

## Identity layers

### opportunity_id

Identifies the underlying market opportunity from:

- chain
- token address
- canonical time bucket

Strategy identity is deliberately excluded.

### correlation_group_id

Groups decisions, outcomes, and experiments that originated from the same
underlying opportunity.

### source_snapshot_id

Identifies a particular raw source record while preserving provenance.

### decision_id

Identifies one strategy's ENTER, WAIT, or REJECT decision.

### outcome_id

Identifies a realized or counterfactual outcome linked to an opportunity.

## Leakage protection

A strategy may only use information that existed at or before its decision.

Future prices, later observations, eventual exits, MFE, MAE, and later
profit/loss may become outcome labels after the fact, but cannot silently
appear in the strategy's decision-time feature set.

## Counterfactual research

Counterfactual evidence is essential to the Foundry.

It will eventually allow the same opportunity to be tested with:

- fixed TP and SL
- trailing profit protection
- trailing stops
- break-even transitions
- partial exits
- dynamic exits
- momentum exits
- liquidity exits
- alternative position sizes
- ENTER versus WAIT versus REJECT

Those alternatives remain correlated simulations of one underlying market
opportunity.

They are not additional independent market observations.

## Historical duplicate protection

Exact backup copies of historical paper evidence must be deduplicated before
research statistics are calculated.

Provenance may preserve every physical copy while the research layer counts the
underlying evidence only once.

## Phase 23 evidence

Phase 23's large strategy archive is useful historical research evidence, but
thousands of Phase 23 strategy evaluations do not automatically represent
thousands of independent market opportunities.

The Foundry links derived research back to underlying opportunities whenever
the historical evidence supports doing so.

## Production boundary

This contract grants no authority to:

- change the Production Champion
- automatically promote a strategy
- reset the Production Paper Account
- control a wallet
- execute real-money trades

The Foundry may eventually autonomously generate, test, evolve, reject, rank,
and recommend strategies.

Activation into Production Paper remains behind the explicit manual
Strategy Headquarters promotion workflow.

## Next stage

Foundation Step 3 builds the first read-only Historical Evidence Lake ingestion
and normalization pipeline using the real evidence discovered during
Foundation Step 1.
