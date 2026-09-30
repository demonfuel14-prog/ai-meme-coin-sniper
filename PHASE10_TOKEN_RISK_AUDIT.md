# Phase 10 Token-Risk Filtering Architecture Audit

## `python/advanced_backtest_engine.py`

- Functions: <none>
- Classes: AdvancedBacktestSummary, AdvancedBacktestResult, AdvancedBacktestEngine

## `python/advanced_backtest_models.py`

- Functions: <none>
- Classes: AdvancedBacktestConfig

## `python/backtest_strategy_adapter.py`

- Functions: <none>
- Classes: BacktestStrategySignal, HistoricalStrategyAdapter

## `python/multi_token_chronological_replay.py`

- Functions: _parse_timestamp
- Classes: MultiTokenReplayError, MultiTokenObservation, MultiTokenChronologicalReplay

## `python/market_regime_classifier.py`

- Functions: <none>
- Classes: MarketRegimeSnapshot, MarketRegimeClassifier

## `python/regime_backtest.py`

- Functions: <none>
- Classes: RecordedBacktestExecution, RecordingExecutionAdapter, RegimeTradeRecord, RegimeBacktestEvidence, RegimeBacktestRunner

## `python/regime_batch.py`

- Functions: _canonical
- Classes: SeededRegimeEvidence, RegimeBatchResult, RegimeBatchRunner

## `python/regime_storage.py`

- Functions: _canonical
- Classes: RegimeStorageError, RegimeEvidenceStore

## `python/strategy.py`

- Functions: _as_float, _as_int, calculate_score, exit_reason
- Classes: <none>

## Phase 10 Evidence Boundary

- Risk decisions use only fields actually present in the historical evidence.
- Missing holder, authority, honeypot, contract-audit, or developer-wallet evidence is not fabricated.
- Risk filtering applies only to simulated historical entries.
- Existing open-position exit processing remains unchanged.
- No wallet connection.
- No real-money execution.
- No automatic Champion promotion or rollback.
- No automatic strategy or risk-threshold selection.
