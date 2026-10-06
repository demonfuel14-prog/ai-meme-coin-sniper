# Phase 24 Command Center preview

Isolated dashboard-development surface. It does not replace the production dashboard and does not mutate trading or Foundry state.

Run locally:

    python command_center_preview.py

Open http://127.0.0.1:5050/. The page attempts the existing read-only Strategy HQ endpoint when integrated with production; standalone preview mode falls back to deterministic mock data. Champion activation is intentionally disabled in this preview until the guarded production integration is reviewed and tested.
