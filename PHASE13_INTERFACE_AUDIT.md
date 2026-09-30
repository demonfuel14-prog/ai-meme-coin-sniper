# Phase 13 Interface Audit

Baseline: `phase12-complete`

Phase 13 adds long-duration simulation-only paper-soak infrastructure.

## `python/portfolio_risk_manager.py`

- `PortfolioRiskManager`

## `python/risk_managed_backtest.py`

- `RiskManagedBacktestEvidence`
- `RiskManagedBacktestRunner`

## `python/stress_failure_contract.py`

- `StressSafetyBoundary`
- `safety_boundary`

## `python/stress_failure_models.py`

- `StressFault`
- `StressScenario`
- `StressResult`

## `python/deterministic_fault_injector.py`

- `DeterministicFaultInjector`

## `python/stress_invariants.py`

- `InvariantReport`
- `check_stress_invariants`

## `python/stress_batch.py`

- `SeedStressResult`
- `StressBatch`
- `run_seed_batch`

## `python/stress_reconciliation.py`

- `ReconciliationItem`
- `StressReconciliationReport`
- `reconcile_stress_evidence`

## `python/stress_storage.py`

- `build_stress_document`
- `save_stress_document`
- `load_stress_document`

## `python/stress_status.py`

- `read_stress_status`
