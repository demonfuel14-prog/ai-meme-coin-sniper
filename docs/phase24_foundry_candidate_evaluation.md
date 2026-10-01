# Phase 24 Autonomous Strategy Foundry

## Foundation Step 8 ? Canonical Candidate Evaluation Engine

Step 8 connects the Step 7 Strategy Genome V2 research population to one
canonical pre-decision feature snapshot per market Opportunity.

The central scientific rule remains:

**one underlying market Opportunity equals one independent market sample.**

If 240 strategies evaluate that Opportunity, the Foundry records 240
correlated strategy decisions, not 240 independent market observations.

## Candidate decisions

Every complete Strategy Genome V2 can produce one of three pre-trade
decisions:

- ENTER
- WAIT
- REJECT

The decision engine evaluates the candidate's entry, confirmation,
momentum, liquidity, risk, regime, and execution requirements against a
leakage-safe feature snapshot.

Missing required information is not invented.

A candidate normally returns WAIT when a required pre-decision feature is
unavailable.

An explicit genome policy may instead reject missing risk data.

## Canonical feature snapshot

The Step 8 feature snapshot is a narrow bridge from the Step 5 Unified
Intelligence Context into candidate evaluation.

It contains only information that may legitimately exist at decision time.

It includes canonical:

- Opportunity ID;
- correlation-group ID;
- Unified Intelligence context ID;
- decision timestamp;
- base score;
- confirmation count;
- breakout/pullback state;
- buying pressure;
- momentum acceleration;
- liquidity and liquidity state;
- token-risk grade;
- market regime;
- setup quality;
- expected slippage;
- expected latency;
- expected after-cost edge.

Outcome information is forbidden.

Realized P/L, future price, exit result, MFE, MAE, counterfactual outcome,
and other future/outcome values cannot be supplied as decision features.

## Correlated-evidence accounting

Each candidate evaluation contributes:

- zero independent market samples;
- one correlated strategy decision.

Each canonical Opportunity evaluation batch contributes:

- exactly one independent market Opportunity;
- any number of correlated candidate decisions.

This prevents a 240-strategy swarm from turning one token/time event into
240 fake independent observations.

Duplicate identical batch inputs are deduplicated during accounting.

The same Opportunity cannot be supplied with conflicting canonical
context identity.

## Fixed versus trailing research

Fixed TP/SL, trailing-profit, trailing-stop, hybrid, partial, dynamic, and
other exit architectures may all evaluate the same Opportunity.

Their candidate decisions retain different ruleset fingerprints while
sharing the same underlying Opportunity and correlation identity.

This creates the correct foundation for later counterfactual exit
comparison.

## Determinism

Candidate evaluation IDs are deterministic from:

- complete ruleset fingerprint;
- candidate identity;
- canonical Opportunity;
- correlation group;
- Unified Intelligence context;
- decision timestamp;
- safe feature snapshot;
- action;
- reasons;
- missing required features.

Repeating the same evaluation therefore produces the same identity.

## Production boundary

Step 8 is research-only.

It cannot:

- promote a Production Champion;
- mutate the current Champion;
- rewrite paper history;
- access a wallet;
- execute real-money trades.

The current production paper system remains isolated.

## Next step

Foundation Step 9 builds the counterfactual execution and outcome
evaluation layer.

That layer will let complete Foundry strategies replay ENTER decisions
through realistic fees, slippage, liquidity, fills, latency, fixed exits,
trailing exits, partial exits, break-even exits, dynamic exits, and other
management systems while preserving the same canonical Opportunity
identity.
