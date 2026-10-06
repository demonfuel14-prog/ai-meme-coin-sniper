# Phase 24 AI Sniper Command Center

This branch contains the isolated, read-only Command Center preview for the infrastructure migration. It does **not** replace or mutate the production trading runtime.

## Design contract

The three approved concept images are visual references only. The dashboard itself is rendered from HTML, CSS, SVG, and JavaScript so balances, PnL, trade counts, strategy scores, lifecycle states, risk values, research results, and charts can update without replacing artwork.

The landing screen is a fixed 16:9 cinematic campus with the environment itself acting as navigation. There is no sidebar and no scrolling. The central Command Center and each surrounding facility are coded, labeled, hover-reactive, and clickable.

The Strategy HQ workspace recreates the approved reference structure with a live current-strategy panel, AI Strategy Engine, lifecycle status, Search & Evolution telemetry, five candidate consoles, Top 5 leaderboard, candidate detail panel, and guarded promote control.

The other facility workspaces recreate the approved interior concepts:
- **Main Command Center** — live portfolio and execution overview around a holographic core.
- **Market Radar** — scanning telemetry, radar globe, opportunity feed, regime/risk intelligence, and pipeline state.
- **Live Trading Floor** — updateable position pods, execution metrics, market displays, and recent activity.
- **AI Research Lab** — experiment counts, research telemetry, walk-forward evidence, and recent mutations.
- **Risk & Security Center** — exposure/drawdown telemetry, risk state, emergency-stop status, and protection systems.
- **Performance Vault** — after-fee performance KPIs, equity visualization, verified data, and trade statistics.

## Performance

The visual system is intentionally lightweight for the temporary server:
- no WebGL or canvas renderer;
- no video backgrounds;
- no reference-image layers;
- motion uses CSS transforms/opacity where possible;
- animations pause while the browser tab is hidden;
- reduced-motion preferences are respected;
- read-only telemetry refreshes every 10 seconds.

Most visual rendering work is performed by the browser, not the Flask preview server.

## Run the preview

    python command_center_preview.py

Open port 5050 in a browser. The preview server provides deterministic simulation telemetry so every dynamic display can be reviewed before the final production data adapter is connected.

## Data and safety contract

The frontend is structured around existing read-only endpoint families for portfolio/execution, Foundry Strategy HQ, market intelligence, research, risk, emergency-stop status, and historical performance.

The preview intentionally contains no request to /api/foundry/activate, /api/foundry/rollback, /phase23/evolution/promote, or emergency-stop mutation endpoints.

Production strategy activation remains outside this preview and must preserve all existing gates: the candidate must be **QUALIFIED**, the password gate must pass, and the user must explicitly confirm the promotion. Automatic Champion promotion, wallet authority, and real-money execution authority remain disabled in the preview.
