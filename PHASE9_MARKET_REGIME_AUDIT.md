# Phase 9 Market-Regime Testing Architecture Audit

Phase 9 consumes the frozen Phase 8 backtesting system.

## `python/advanced_backtest_engine.py`

- Lines: 198
- Functions: <none>
- Classes: AdvancedBacktestSummary, AdvancedBacktestResult, AdvancedBacktestEngine

## `python/advanced_backtest_models.py`

- Lines: 54
- Functions: <none>
- Classes: AdvancedBacktestConfig

## `python/backtest_metrics.py`

- Lines: 110
- Functions: calculate_backtest_metrics
- Classes: AdvancedBacktestMetrics

## `python/advanced_backtest_batch.py`

- Lines: 104
- Functions: _canonical_json, fingerprint_batch_payload
- Classes: SeededBacktestResult, BacktestBatchResult, BacktestBatchRunner

## `python/advanced_backtest_storage.py`

- Lines: 136
- Functions: _canonical
- Classes: AdvancedBacktestStorageError, AdvancedBacktestResultStore

## `python/advanced_backtest_status.py`

- Lines: 69
- Functions: build_advanced_backtest_status
- Classes: <none>

## `python/backtest_train_validation.py`

- Lines: 166
- Functions: _timestamp, protected_chronological_split
- Classes: BacktestSplitError, ProtectedDatasetSplit, ProtectedEvaluationResult, ProtectedTrainValidationRunner

## `python/multi_token_chronological_replay.py`

- Lines: 95
- Functions: _parse_timestamp
- Classes: MultiTokenReplayError, MultiTokenObservation, MultiTokenChronologicalReplay

## `python/historical_observation_schema.py`

- Lines: 162
- Functions: <none>
- Classes: <none>

## `python/strategy.py`

- Lines: 85
- Functions: _as_float, _as_int, calculate_score, exit_reason
- Classes: <none>

## `python/execution_simulator.py`

- Lines: 703
- Functions: calculate_slippage, validate_execution_quality, calculate_latency_price_move, calculate_execution_costs, create_execution_metadata, log_simulated_execution, summarize_execution_history, finalize_execution, get_execution_model_config, simulate_execution
- Classes: SimulatedExecution

## Phase 9 Safety Boundary

- Historical observations remain read-only evidence.
- Regime features must use past observations only.
- Future observations cannot alter earlier regime labels.
- Regime labels cannot connect a wallet.
- Regime labels cannot execute real-money trades.
- Regime labels cannot promote or roll back a Champion.
- Regime testing cannot automatically select strategy parameters.
- Regime evidence cannot automatically change trading behavior.
