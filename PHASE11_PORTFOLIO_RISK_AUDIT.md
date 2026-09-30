# Phase 11 Position & Portfolio Risk Architecture Audit

## `python/advanced_backtest_engine.py`

- Functions: <none>
- Classes: AdvancedBacktestSummary, AdvancedBacktestResult, AdvancedBacktestEngine

## `python/advanced_backtest_models.py`

- Functions: <none>
- Classes: AdvancedBacktestConfig

## `python/backtest_portfolio.py`

- Functions: <none>
- Classes: BacktestPortfolio

## `python/backtest_position.py`

- Functions: open_position, apply_sell
- Classes: BacktestPosition, PositionExitResult

## `python/backtest_position_sizing.py`

- Functions: <none>
- Classes: PositionSizeDecision, FixedDollarPositionSizer

## `python/backtest_metrics.py`

- Functions: calculate_backtest_metrics
- Classes: AdvancedBacktestMetrics

## `python/risk_filtered_strategy.py`

- Functions: <none>
- Classes: RiskFilteredSignal, RiskFilteredStrategyAdapter

## `python/token_risk_engine.py`

- Functions: <none>
- Classes: TokenRiskEngine

## `python/token_risk_backtest.py`

- Functions: <none>
- Classes: TokenRiskBacktestEvidence, TokenRiskBacktestRunner

## `python/market_regime_classifier.py`

- Functions: <none>
- Classes: MarketRegimeSnapshot, MarketRegimeClassifier

## Phase 11 Safety Boundary

- Historical/simulation-only portfolio risk.
- Existing BacktestPortfolio remains the accounting authority.
- Existing execution simulator remains unchanged.
- Existing stop-loss/take-profit lifecycle remains unchanged.
- Existing Phase 10 token-risk filter remains available.
- Portfolio risk may cap or block simulated entries.
- Portfolio risk does not create forced live orders.
- No leverage or borrowing is introduced.
- No short selling is introduced.
- No wallet connection.
- No private-key or seed-phrase handling.
- No real-money execution.
- No automatic Champion promotion or rollback.
- No automatic risk-parameter selection.
