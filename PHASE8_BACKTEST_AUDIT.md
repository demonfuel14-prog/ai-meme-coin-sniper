# Phase 8 Advanced Backtesting Architecture Audit

This audit freezes the interfaces Phase 8 is allowed to consume.

## `python/backtesting.py`

- Lines: 0
- Bytes after BOM-safe decode: 0
- Top-level functions: <none>
- Top-level classes: <none>

## `python/historical_backtest_bridge.py`

- Lines: 278
- Bytes after BOM-safe decode: 6664
- Top-level functions: <none>
- Top-level classes: HistoricalBacktestBridgeError, HistoricalBacktestBridge

## `python/historical_data_quality.py`

- Lines: 167
- Bytes after BOM-safe decode: 5028
- Top-level functions: _finite_number
- Top-level classes: HistoricalDataQualityError, HistoricalDataQualityResult, HistoricalDataQualityValidator

## `python/strategy.py`

- Lines: 85
- Bytes after BOM-safe decode: 1865
- Top-level functions: _as_float, _as_int, calculate_score, exit_reason
- Top-level classes: <none>

## `python/strategy_parameter_registry.py`

- Lines: 343
- Bytes after BOM-safe decode: 7845
- Top-level functions: get_parameter_registry, get_parameter_definition, _validate_integer_parameter, _validate_number_parameter, validate_parameter_value, validate_strategy_parameters, get_default_strategy_parameters, merge_strategy_parameters
- Top-level classes: StrategyParameterValidationError

## `python/execution_simulator.py`

- Lines: 703
- Bytes after BOM-safe decode: 16665
- Top-level functions: calculate_slippage, validate_execution_quality, calculate_latency_price_move, calculate_execution_costs, create_execution_metadata, log_simulated_execution, summarize_execution_history, finalize_execution, get_execution_model_config, simulate_execution
- Top-level classes: SimulatedExecution

## `python/paper_trading.py`

- Lines: 932
- Bytes after BOM-safe decode: 27584
- Top-level functions: _number, _liquidity_usd, _now
- Top-level classes: PaperTradingError, PaperTrader

## Phase 8 Safety Boundary

- Historical datasets are read-only evidence.
- Chronological replay must prevent look-ahead leakage.
- Execution simulation must use deterministic seeds.
- Realistic fees, slippage, liquidity, latency, failures and partial fills are preserved.
- Candidate backtests cannot promote a Champion.
- Candidate backtests cannot roll back a Champion.
- Candidate backtests cannot connect a wallet.
- Candidate backtests cannot execute real-money trades.
- Parameter testing is evidence generation only; no automatic strategy selection.
