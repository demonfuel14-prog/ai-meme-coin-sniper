# Phase 24 Foundry Runtime Orchestration

Step 29 wires the verified Foundry into the long-running Railway simulation runtime.

The worker starts only after the production paper epoch is resolved, seeds a bounded 240-candidate research-only swarm into the persistent Strategy Store, refreshes orchestration state every five minutes, and exposes `/phase24/foundry` for health verification.

Safety remains fail-closed: automatic production promotion is disabled, Foundry activation remains disconnected from the production execution runtime, seed candidates are not qualified without independent Opportunity evidence, and the worker has no wallet or real-money execution authority.