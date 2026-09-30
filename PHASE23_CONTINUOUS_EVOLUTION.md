# Phase 23 â€” Continuous Strategy Evolution Engine

Phase 23 adds a persistent, research-only population of 64 independent shadow strategies. Each strategy has its own positions and simulated outcomes and is not constrained by the normal paper account balance, TP/SL lifecycle, pauses, or closures. Research uses no wallet and has no real-money execution authority.

Strategies are ranked by evidence with minimum-trade gating, Wilson 95% lower confidence, expectancy, profit factor, and drawdown. The population continuously retains elites and creates mutated/recombined descendants. State and the Top-5 leaderboard persist under the production data directory across Railway restarts.

The dashboard exposes the Top 5 and gives each eligible strategy a PROMOTE TO BOT button. Promotion requires a deliberate user click plus server-side explicit confirmation, validates the strategy against the canonical strategy registry, creates a pre-promotion rollback snapshot, and atomically replaces the normal paper bot Champion. Automatic production promotion remains disabled. Research continues after manual promotion.