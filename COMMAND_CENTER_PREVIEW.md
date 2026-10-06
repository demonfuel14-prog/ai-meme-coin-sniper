# Phase 24 AI Sniper Command Center

This branch contains the isolated Command Center dashboard for the infrastructure migration. The visual environment is fully coded; the approved concept images are reference targets only and are not rendered as dashboard backgrounds.

## Design contract

The landing screen is a fixed 16:9 cinematic campus with the environment itself acting as navigation. There is no sidebar and no scrolling. The central Command Center and each surrounding facility are coded, labeled, hover-reactive, and clickable.

The Strategy HQ workspace recreates the approved reference structure with a current-strategy panel, AI Strategy Engine, lifecycle status, Search & Evolution telemetry, five candidate consoles, Top 5 leaderboard, selected-strategy detail surface, and guarded Champion controls.

Facility workspaces:
- **Main Command Center** — portfolio/execution overview plus protected runtime status, Emergency Stop and Resume Trading controls.
- **Market Radar** — scanning telemetry, opportunity feed, momentum, liquidity, regime and token-risk intelligence.
- **Live Trading Floor** — position pods, execution metrics, market displays and recent activity.
- **Strategy HQ** — Foundry Top 5, qualification lifecycle, candidate telemetry, QUALIFIED-only Champion promotion and manual rollback.
- **AI Research Lab** — experiment counts, research telemetry, walk-forward evidence and mutations.
- **Risk & Security Center** — exposure/drawdown telemetry, protection systems and password-protected Daily TP/SL editor.
- **Performance Vault** — after-fee KPIs, live equity curve, verified data and trade statistics.

## Performance

The visual system is intentionally lightweight:
- no WebGL or canvas renderer;
- no video backgrounds;
- no reference-image layers;
- motion uses CSS transforms/opacity where possible;
- animations pause while the browser tab is hidden;
- reduced-motion preferences are respected;
- telemetry refreshes every 10 seconds.

Most visual rendering work is performed by the browser rather than the Flask server.

## Railway history and persistent data

While the Railway volume has not yet been mounted on the target host, the preview falls back to the last known healthy Railway runtime history recovered from production logs. This is labeled **RAILWAY HISTORY** in the UI and is never represented as current live trading.

When the migrated persistent volume is mounted and the target process is started with `DATA_DIR` pointing to that volume, the same server prefers authoritative persisted state such as:
- `paper_trade_history.json`
- `scanner_state.json`
- `daily_limit_config.json`
- `daily_limit_state.json`
- `emergency_stop_state.json`
- `foundry_strategy_store.json`
- `foundry_active_champion.json`

No Railway secret value is copied into source control.

## Protected controls

The Command Center preserves the old dashboard authorization model. The password itself is never embedded in the frontend or repository; the server reads the existing `CONTROL_PASSWORD` environment variable at runtime.

Protected operations:
- Daily TP/SL updates require the control password. TP must be above $0 and SL must be below $0.
- Emergency Stop and Resume Trading require the control password.
- Foundry Champion activation requires a **QUALIFIED** strategy, the control password, and the exact confirmation phrase `USE THIS STRATEGY`.
- Champion rollback requires the control password and the exact confirmation phrase `ROLLBACK`.

Automatic Champion promotion, unattended promotion, automatic rollback and real-money execution authority remain disabled. These controls act on the paper/simulation runtime only.

## Run the preview

    python command_center_preview.py

Open port 5050. The `/health` response states whether the UI is using `railway_history` or an authoritative `persistent_volume`.
