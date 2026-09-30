# Phase 18 â€” Execution-Interface Simulator

Phase 18 adds a production-quality simulation-only order interface around the existing paper execution model.

## Capabilities
- normalized simulated order requests
- deterministic order and idempotency identities
- acknowledgements
- partial-fill handling
- rejection and timeout handling
- cancellation
- retry/idempotency protection
- existing simulated fee/slippage/latency receipt bridge
- explicit state-machine transitions
- reconciliation
- duplicate conflict protection
- atomic persistence and restart recovery
- deterministic fault injection
- adapter conformance/readiness
- minimized read-only `/phase18/execution` status

## Safety boundary
- Simulation/paper trading only.
- Existing production paper epoch is not reset.
- Existing paper-trading execution behavior is not replaced in Phase 18.
- Real-money execution is disabled.
- Live-order submission is disabled.
- Wallet integration is disabled.
- Automatic Champion promotion remains disabled.
- No wallet, private key, seed phrase, transaction signing, exchange credential, funding, or live-order integration is added.

Steps 1â€“19 remain on the Phase 18 branch. Step 20 runs the full regression and safety audit, fast-forwards main once, waits for Railway, performs read-only production-paper acceptance, and then freezes the accepted release as `phase18-complete`.