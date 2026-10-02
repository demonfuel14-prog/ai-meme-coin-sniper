# Phase 24 Foundry Startup Healthcheck Repair

The autonomous Foundry research pipeline performs substantially more work
than the original seed-only Foundry cycle.

The original runtime worker executed its first Foundry cycle synchronously
inside `start_worker()`. Because `run_bot.py` starts the Foundry before the
dashboard/web server finishes startup, a long research cycle could prevent
Railway from receiving an HTTP response from `/health` during deployment.

The repair makes Foundry research startup asynchronous:

1. `start_worker()` creates the background worker and returns immediately.
2. The worker waits a short bounded startup delay.
3. The web server can bind and satisfy Railway `/health`.
4. The Foundry performs its first research cycle in the background.
5. Normal Foundry research cadence continues afterward.

This repair does not:

- reset paper trading state;
- change the production Champion;
- enable automatic Champion promotion;
- connect Foundry to production execution;
- grant wallet authority;
- grant real-money execution authority.

Foundry remains research-only and simulation-only.