# Phase 12 Interface Audit

Baseline: `phase11-complete`

This audit captures the public Phase 11 Python surface before Phase 12 stress and failure testing is added.

Phase 12 must remain simulation-only and must not add wallet, live-order, leverage, borrowing, Champion-promotion, or real-money authority.

## `python/position_portfolio_risk_contract.py`

- `PORTFOLIO_RISK_DECISIONS`
- `PORTFOLIO_RISK_DIMENSIONS`
- `PORTFOLIO_RISK_SAFETY_BOUNDARIES`
- `POSITION_PORTFOLIO_RISK_CONTRACT_VERSION`
- `validate_portfolio_risk_decision`

## `python/position_portfolio_risk_config.py`

- `POSITION_PORTFOLIO_RISK_CONFIG_VERSION`
- `PositionPortfolioRiskConfig`

## `python/position_portfolio_risk_models.py`

- `EntryPortfolioRiskDecision`
- `POSITION_PORTFOLIO_RISK_MODEL_VERSION`
- `PortfolioExposureCaps`
- `PortfolioRiskSnapshot`

## `python/portfolio_risk_snapshot.py`

- `PORTFOLIO_RISK_SNAPSHOT_VERSION`
- `build_portfolio_risk_snapshot`

## `python/portfolio_exposure_risk.py`

- `PORTFOLIO_EXPOSURE_RISK_VERSION`
- `calculate_exposure_caps`

## `python/portfolio_cash_reserve_risk.py`

- `PORTFOLIO_CASH_RESERVE_RISK_VERSION`
- `calculate_cash_reserve_cap`

## `python/portfolio_drawdown_guard.py`

- `PORTFOLIO_DRAWDOWN_GUARD_VERSION`
- `PortfolioDrawdownGuard`

## `python/position_loss_budget.py`

- `POSITION_LOSS_BUDGET_VERSION`
- `calculate_loss_budget_cap`

## `python/portfolio_risk_manager.py`

- `PORTFOLIO_RISK_MANAGER_VERSION`
- `PortfolioRiskManager`

## `python/risk_managed_backtest.py`

- `RISK_MANAGED_BACKTEST_VERSION`
- `RiskManagedBacktestEvidence`
- `RiskManagedBacktestRunner`

## `python/portfolio_risk_comparison.py`

- `PORTFOLIO_RISK_COMPARISON_VERSION`
- `PortfolioRiskComparison`
- `PortfolioRiskComparisonRunner`

## `python/portfolio_exposure_stress.py`

- `PORTFOLIO_EXPOSURE_STRESS_VERSION`
- `PortfolioExposureScenario`
- `PortfolioExposureScenarioResult`
- `PortfolioExposureStressRunner`

## `python/portfolio_drawdown_stress.py`

- `PORTFOLIO_DRAWDOWN_STRESS_VERSION`
- `PortfolioDrawdownScenario`
- `PortfolioDrawdownScenarioResult`
- `PortfolioDrawdownStressRunner`

## `python/regime_portfolio_risk.py`

- `REGIME_PORTFOLIO_RISK_VERSION`
- `RegimePortfolioRiskCell`
- `build_regime_portfolio_risk_evidence`

## `python/portfolio_risk_batch.py`

- `PORTFOLIO_RISK_BATCH_VERSION`
- `PortfolioRiskBatchResult`
- `PortfolioRiskBatchRunner`
- `SeededPortfolioRiskResult`

## `python/portfolio_risk_storage.py`

- `PORTFOLIO_RISK_STORAGE_VERSION`
- `PortfolioRiskEvidenceStore`
- `PortfolioRiskStorageError`

## `python/portfolio_risk_status.py`

- `PORTFOLIO_RISK_STATUS_VERSION`
- `build_portfolio_risk_status`
