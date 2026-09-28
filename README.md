# AI Meme Coin Sniper

An experimental Python meme-coin trading research project with paper trading, simulated execution, Champion/Challenger strategy testing, and a protected Learning Engine.

The project evaluates strategy changes through simulation and evidence before they can affect the Champion strategy. Phase 3 does not automatically promote generated Challengers.

## Phase 3 — Learning Engine

Phase 3 adds a protected Learning Engine on top of the existing paper-trading and Champion/Challenger infrastructure.

The Learning Engine can:

- build a clean learning dataset from closed paper trades;
- preserve market conditions captured around trade signals;
- analyze feature, score-component, exit, and entry-quality patterns;
- manage strategy parameters through a validated registry;
- generate safe, registry-adjacent Challenger candidates;
- create proposals for score-threshold, stop-loss, and take-profit changes;
- require protected minimum evidence before proposals;
- separate development and holdout data;
- detect dataset or split tampering with deterministic fingerprints;
- persist proposal and learning history safely across restarts;
- recover missing learning events after proposal persistence;
- expose a read-only Learning Engine summary on the dashboard.

## Learning Safety Boundaries

Selection data comes from the protected development split. Holdout data is not eligible for strategy selection.

Entry-time learning features are allowlisted. Outcome data and post-signal execution fields are excluded from selection features.

Strategy proposals require minimum evidence from the current Champion protected development data.

Candidate parameters must pass the strategy registry and are limited to safe single-parameter changes.

Automatic weak-performance proposals are limited to one adjacent increase in `score_threshold`. The automatic path does not infer stop-loss or take-profit changes from aggregate performance.

Generated proposals do not automatically promote themselves. `automatic_promotion_allowed` remains false.

## Strategy Parameters

Phase 3 protects three Challenger-testable strategy parameters:

- `score_threshold`: default 65, range 5-80, step 5
- `stop_loss_pct`: default 7.5, range 2.5-25, step 2.5
- `take_profit_pct`: default 20, range 5-50, step 5

Candidate generation changes only one registered parameter at a time using an adjacent registry step.

## Protected Evidence

An automatic strategy proposal requires at least:

- 25 Champion development rows;
- 25 usable outcome rows;
- 5 winning rows;
- 5 losing rows.

Evidence is bound to the protected selection dataset fingerprint. Raw learning rows are not exposed through the Learning Engine dashboard API.

## Persistence and Recovery

Phase 3 includes atomic proposal and Learning History writes, deterministic Learning History IDs, duplicate prevention, corruption checks, restart-safe recovery, and idempotent recovery across process restarts.

Runtime histories are excluded from Git, including `python/paper_trade_history.json`, `python/strategy_proposal_history.json`, and `python/learning_history.json`.

## Dashboard

The dashboard exposes a read-only Learning Engine API and UI summary. It can report evaluation count, latest result, Champion version, proposal ID, protected evidence counts, current parameters, and the selection dataset fingerprint.

The dashboard does not run strategy evaluation, create proposals, or write Learning History.

## Verification

Phase 3 has automated coverage across dataset construction, feature analysis, score-component analysis, exit analysis, entry-quality analysis, parameter validation, candidate generation, proposal validation, learning safeguards, protected evidence, persistence, dashboard exposure, historical candidate generation, fresh-process recovery, and full cross-layer integration.

The full Phase 3 integration test exercises the production path from protected closed-trade data through selection and evidence assessment, candidate generation, proposal persistence, Learning History persistence, and the dashboard read-only API.

Current verified repository baseline: **375 tests**.

Run the complete test suite with `py -m pytest -q`.

## Development Status

Phase 1 established the simulation, Challenger-testing, persistence, hosting, monitoring, and recovery foundation.

Phase 2 added realistic execution and paper-trade accounting work.

Phase 3 adds the protected Learning Engine and strategy-proposal pipeline.

The Learning Engine is a research and testing system. Generated candidates are proposals for Challenger evaluation, not evidence that a strategy change is profitable and not permission for automatic promotion.
