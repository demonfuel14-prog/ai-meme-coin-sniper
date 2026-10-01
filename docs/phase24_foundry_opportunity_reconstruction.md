# Phase 24 Autonomous Strategy Foundry
## Foundation Step 4 — Canonical Opportunity Reconstruction + Correlation Linkage

### Purpose

Foundation Step 4 reconstructs the independent market Opportunities that
form the statistical foundation of the Autonomous Strategy Foundry.

The central rule is:

> One underlying token/time market Opportunity is one independent sample.

Thousands of strategies may evaluate the same Opportunity. Fixed exits,
trailing exits, hybrid exits, partial exits, ENTER/WAIT/REJECT decisions,
counterfactual outcomes, execution simulations, and research systems may
all attach evidence to that Opportunity.

They do not create thousands of independent market observations.

### Inputs

Step 4 consumes the deterministic normalized evidence produced by
Foundation Step 3.

Only records classified as independent market observations may seed a
canonical Opportunity.

Derived research evidence cannot seed an independent Opportunity.

### Required market identity

A market Opportunity requires:

- explicit token address;
- explicit observation time.

A source container key is retained as provenance but is not silently
promoted into a missing token address.

Missing identity remains unresolved rather than invented.

### Canonical token/time grouping

Market records with the same explicit token address and canonical UTC
observation timestamp belong to the same independent Opportunity group.

Input ordering does not affect grouping.

The canonical anchor is selected deterministically.

All market records in the same token/time group remain attached as source
evidence, but the group contributes exactly one independent sample.

### Step 2 identity bridge

The deterministic market anchor is passed through the Foundation Step 2
`build_market_opportunity` contract.

That means Step 4 uses the already-established canonical Opportunity
identity and provenance rules instead of inventing a second competing
identity system.

### Correlation identity

Each canonical Opportunity receives a deterministic correlation group.

Every linked decision, outcome, execution record, counterfactual, and
derived research record carries:

- its own evidence identity;
- the canonical Opportunity ID;
- the same correlation-group identity.

This allows the Foundry to compare many strategy variants on the same
underlying opportunity without treating those variants as independent
market samples.

### Temporal linkage

Non-market evidence links only to the latest same-token Opportunity at or
before its entry/decision/reference time.

Future market observations are never linked backward to earlier
decisions.

The default linkage window is bounded to 30 minutes.

Evidence outside that window remains unresolved rather than being forced
onto an unrelated Opportunity.

### Closed-trade protection

For a closed trade, entry/open/decision time is used for correlation.

A record containing only an exit/closed timestamp is not attached to a
market Opportunity near the exit.

This prevents the Foundry from accidentally identifying a trade using
future information from the end of the trade.

### Fixed vs trailing research

Fixed TP/SL, trailing TP/SL, hybrid exits, break-even transitions,
partial exits, momentum exits, liquidity exits, and time exits can all be
evaluated against the same Opportunity.

Their outcomes remain correlated evidence.

This is required for legitimate counterfactual comparisons such as:

- same token;
- same market snapshot;
- same entry opportunity;
- fixed TP/SL outcome;
- trailing TP/SL outcome.

The comparison can therefore measure the exit architecture rather than
confounding the result with different underlying market opportunities.

### Independent sample accounting

Independent sample contribution:

- canonical market Opportunity: 1
- strategy decision: 0
- realized paper outcome: 0
- counterfactual outcome: 0
- execution evidence: 0
- derived research evidence: 0
- open-position context: 0

The number of strategies researching an Opportunity never changes its
independent sample contribution.

### Unresolved evidence

Evidence is deliberately left unresolved when safe correlation cannot be
established.

Examples include:

- missing explicit token address;
- missing market observation time;
- missing entry/decision time;
- invalid timestamp;
- no matching token Opportunity;
- only a future Opportunity exists;
- matching Opportunity is outside the bounded linkage window.

Unresolved evidence is preserved for later analysis. It is not guessed
into a correlation.

### Authority

This subsystem is research-only.

- automatic Production Champion promotion: false
- Champion mutation authority: false
- paper-history mutation authority: false
- wallet authority: false
- real-money execution authority: false

The Production Champion remains controlled by the existing deliberate
manual promotion workflow.