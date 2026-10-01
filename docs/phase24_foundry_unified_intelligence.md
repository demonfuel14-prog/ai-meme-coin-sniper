# Phase 24 Autonomous Strategy Foundry
## Foundation Step 5 — Unified Intelligence Context + Feature Availability Ledger

### Purpose

Foundation Step 5 creates the common decision-time intelligence surface
used by the Autonomous Strategy Foundry.

Every future Foundry strategy must evaluate an Opportunity from the same
canonical, leakage-safe context rather than independently interpreting
historical data.

The Unified Intelligence Context is the bridge between:

- canonical market Opportunities;
- multi-timeframe momentum;
- liquidity quality;
- entry confirmation;
- token risk;
- market regime;
- setup quality;
- execution-cost and capacity estimates;
- future legitimate decision-time intelligence.

### Core rule

A feature may influence a strategy only when the system can establish
that the feature was available at or before that strategy's decision
time.

Every feature therefore carries an `available_at` timestamp.

A feature without a valid availability timestamp is blocked.

A feature that became available after the decision is blocked.

### Feature Availability Ledger

Every context contains a Feature Availability Ledger.

Each ledger entry records:

- feature key;
- intelligence family;
- raw value;
- value state;
- availability timestamp;
- source evidence identity;
- source path;
- decision-time eligibility;
- block reason when unavailable.

The ledger is the audit trail.

The `decision_features` mapping is the leakage-safe view that a strategy
may actually consume.

### Safe serialization

A blocked feature remains visible in the audit ledger so researchers can
see that the data existed.

Its value is removed from the safe serialized decision context.

This prevents accidental future-data exposure while preserving an audit
record explaining why the feature was blocked.

### Explicit null vs missing

The Foundry does not silently fill missing data.

An explicitly observed null value is preserved as `EXPLICIT_NULL`.

A required feature that is absent or explicitly null is reported through
`missing_required_features`.

A required feature that exists but was unavailable at decision time is
reported through `blocked_required_features`.

These are different conditions and must remain distinguishable.

### Intelligence families

The initial canonical families are:

- market;
- momentum;
- liquidity;
- confirmation;
- risk;
- regime;
- execution;
- setup quality.

Unknown legitimate measurable market fields remain available as generic
market features rather than being discarded.

This allows the feature system to grow without silently losing evidence.

### Supplemental intelligence

Existing and future Phase 24 intelligence engines may attach
Supplemental Features.

A Supplemental Feature must provide:

- feature key;
- value;
- availability timestamp;
- optional explicit family;
- source evidence identity;
- source path;
- evidence role.

Permitted decision-time evidence roles are:

- `market_context`;
- `decision_context`;
- `execution_estimate`.

Outcome and post-decision research roles are rejected.

### Existing Phase 24 intelligence bridge

The Supplemental Feature contract is intentionally capable of carrying
the existing Phase 24 research surfaces into the Foundry, including:

- Multi-Timeframe Momentum;
- Liquidity Quality Intelligence;
- Entry Confirmation Engine;
- Market Regime Intelligence;
- Token Risk Intelligence;
- Setup-Specific Position Sizing inputs;
- execution-cost and liquidity-capacity estimates.

Step 5 establishes the contract and safety boundary.

Later Foundry stages may add adapters that populate these features from
the existing engines.

### Correlated evidence

Realized outcomes, counterfactual outcomes, execution outcomes, and
derived research remain attached to the same Opportunity through Step 4
correlation identity.

They are references for evaluation.

They are not automatically decision features.

This distinction prevents the Foundry from training on information that
would not have existed when the strategy made its decision.

### Fixed vs trailing protection

Fixed TP/SL, trailing TP/SL, hybrid exits, break-even transitions,
partial exits, dynamic exits, momentum exits, liquidity exits, and time
exits may all produce different outcomes for the same Opportunity.

Those later outcomes do not change the Opportunity's original Unified
Intelligence Context.

Therefore a fixed-vs-trailing comparison can use:

- the same Opportunity;
- the same entry-time feature context;
- the same information availability boundary;
- different exit architectures.

This isolates exit behavior instead of contaminating the comparison with
different entry information.

### Context identity

Context identity is deterministic.

It depends on:

- context contract version;
- Opportunity identity;
- decision time;
- leakage-safe feature ledger;
- required-feature contract.

Correlated outcomes are deliberately excluded from context identity.

Attaching a later winning or losing result therefore cannot retroactively
change the identity of the information that was available at entry.

### Production authority

Foundation Step 5 is research-only.

- automatic Production Champion promotion: false
- Champion mutation authority: false
- paper-history mutation authority: false
- wallet authority: false
- real-money execution authority: false

The Production Champion remains under the existing deliberate manual
promotion workflow.