# Phase 24 Autonomous Strategy Foundry
## Foundation Step 6 — Strategy Genome V2 + Search-Space Registry

### Purpose

Foundation Step 6 defines the complete strategy language used by the
Autonomous Strategy Foundry.

Earlier Phase 23 research primarily varied a small set of parameters.

Strategy Genome V2 expands the research representation so the Foundry
can eventually generate and compare complete strategies across:

- entry logic;
- multi-timeframe momentum;
- liquidity;
- confirmation;
- token risk;
- market regime;
- position sizing;
- exit architecture;
- portfolio controls;
- realistic execution constraints.

Step 6 defines the language and search-space contract only.

It does not start autonomous evolution and it has no Production Champion
authority.

## Genome sections

A Strategy Genome V2 contains:

### Entry

- base score threshold;
- minimum confirmation count;
- breakout requirement;
- pullback permission;
- buying-pressure threshold;
- missing-confirmation behavior.

### Momentum

- enable/disable;
- 1-minute weight;
- 5-minute weight;
- 15-minute weight;
- minimum composite momentum;
- acceleration requirement.

Enabled momentum weights must sum to 1.

### Liquidity

- minimum liquidity;
- minimum liquidity-quality grade;
- minimum turnover;
- stability requirement;
- deterioration rejection.

### Risk

- allowed risk grades;
- missing-risk-data behavior.

### Regime

- allowed regimes;
- blocked regimes.

### Sizing

- base simulated position;
- minimum and maximum simulated position;
- setup-quality adjustment;
- liquidity adjustment;
- risk adjustment;
- maximum liquidity utilization.

Unlimited research capital does not permit unrealistic trade sizing.

### Exit architecture

The Genome can represent:

- fixed TP/SL;
- trailing profit;
- trailing stop;
- hybrid fixed + trailing;
- break-even transitions;
- partial exits;
- dynamic exits;
- momentum exits;
- liquidity deterioration exits;
- time exits.

The exit genome includes parameters for each architecture.

This allows later Foundry stages to compare different exits on the same
underlying Opportunity and the same Step 5 Unified Intelligence Context.

### Regime-adaptive exits

A strategy may contain regime-specific exit profiles.

For example, a research candidate can legitimately encode one exit
profile for a trending regime and another for a choppy regime.

These are hypotheses to be tested by evidence.

The contract does not claim any regime-specific exit is profitable.

### Portfolio controls

- maximum concurrent positions;
- cooldown;
- loss-streak protection;
- maximum drawdown control.

### Execution

The strategy carries realistic execution requirements including:

- maximum tolerated slippage;
- fee schedule;
- network fee;
- maximum latency;
- minimum liquidity;
- liquidity-utilization limit;
- minimum after-cost edge.

Fee rate, network fee, minimum execution liquidity, and execution
liquidity utilization are locked evaluation fields rather than
evolvable strategy advantages.

The Foundry is not allowed to make a candidate look better by choosing
unrealistically cheap execution assumptions.

## Search-Space Registry

The registry is the authoritative list of parameters that later
generation, mutation, recombination, island, and novelty-search systems
may change.

An attempted mutation outside the registry is rejected.

An attempted value outside a registered range is rejected.

The entire resulting genome is validated after an atomic mutation set.

This is especially important for coupled parameters such as the
1m/5m/15m momentum weights.

## Strategy fingerprint

Each complete ruleset receives a deterministic SHA-256-derived genome
fingerprint.

The human strategy ID is excluded from the fingerprint.

Therefore two differently named strategies with identical rules have the
same ruleset fingerprint.

Changing actual strategy logic changes the fingerprint.

This will later support:

- duplicate detection;
- ancestry;
- mutation tracking;
- experiment identity;
- Strategy Store identity;
- Champion comparison;
- reproducible replay.

## Specialist families

The initial registry declares research families for:

- baseline;
- momentum;
- breakout;
- pullback;
- liquidity;
- high confirmation;
- regime adaptive;
- low-frequency / high-quality;
- aggressive momentum;
- conservative risk;
- dynamic sizing;
- adaptive exit;
- fixed-vs-trailing;
- hybrid exit;
- novelty.

These labels do not determine winners.

They create separate future research populations so one family cannot
immediately erase all diversity.

## Scale contract

Active research compute is bounded.

Lifetime research does not have a fixed experiment-count shutdown.

This means the future Foundry may continue producing generations and
experiments indefinitely while still respecting Railway CPU, memory,
queue, and storage limits.

It does not mean every possible mathematical strategy can literally be
enumerated.

## Scientific boundary

Step 6 preserves the earlier Foundry rules:

- one canonical Opportunity is one independent market sample;
- correlated strategy outcomes do not become independent samples;
- future information cannot enter a decision context;
- outcome information cannot become an entry feature;
- fixed/trailing/hybrid comparisons can share the same underlying
  Opportunity;
- realistic execution assumptions remain required;
- profitability must ultimately be evaluated after costs;
- Production Champion promotion remains deliberate and manual.

## Production authority

Strategy Genome V2 is research-only.

- automatic Production Champion promotion: false
- Champion mutation authority: false
- paper-history mutation authority: false
- wallet authority: false
- real-money execution authority: false

No Strategy Genome can directly change the Production Champion.