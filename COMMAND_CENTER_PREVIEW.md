# Phase 24 AI Sniper Command Center

Isolated dashboard-development surface for the Oracle migration. It does **not** replace the production dashboard yet and does not mutate trading or Foundry state.

## Facilities

1. **Strategy HQ** — Top 5 measured strategies, PROMISING → VALIDATION → SEALED TESTING → QUALIFIED pipeline, trade count, win rate, fees, realized PnL and profit factor. Champion activation is locked in preview.
2. **Market Radar** — multi-timeframe momentum, liquidity quality, market regime and token-risk intelligence.
3. **Live Trading Floor** — scanner state, paper balance, executions, open positions, fees, realized PnL, win rate and profit factor.
4. **AI Research Lab** — Phase 21 research, Learning Engine, walk-forward protection and Experiment Database.
5. **Risk & Security Center** — emergency-stop status, token risk, Champion safety and runtime health.
6. **Performance Vault** — historical dataset integrity, observation counts, experiment history and execution performance.

## Run locally or on the temporary preview server

    python command_center_preview.py

Open port 5050 in a browser. The preview server supplies deterministic simulation data so the complete interface can be reviewed before Oracle exists.

## Production integration

The interface uses the existing production read-only endpoints wherever possible. The preview intentionally contains no request to `/api/foundry/activate`, `/api/foundry/rollback`, or emergency-stop mutation endpoints. Those controls remain outside this preview until authentication, confirmation, qualification and rollback behavior are tested against the Oracle deployment.

Safety contract: simulation only; no wallet authority; no real-money execution; no automatic Champion promotion.


## Reference-design completion contract

The preview campus follows the approved AI Sniper Command Center concept: a central neon-blue command tower surrounded by six routed facilities. Every campus building and facility navigation control opens its matching workspace: Market Radar, Live Trading Floor, Strategy HQ, AI Research Lab, Risk & Security Center, and Performance Vault.

Strategy HQ exposes measured Top 5 candidates, lifecycle stages, qualified-only selection visibility, inspection telemetry, and a deliberately locked upgrade control. The preview performs no activation, rollback, emergency-stop mutation, wallet action, or real-money execution.

Facility workspaces include dedicated consoles for radar/liquidity/regime intelligence, trading/positions/execution, learning/walk-forward/experiments, security/capital defense/authority locks, and historical performance/profitability/experiment evidence.
