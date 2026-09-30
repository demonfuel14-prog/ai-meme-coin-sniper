# Phase 14 Interface Audit

## Baseline

Phase 14 starts from the frozen annotated `phase13-complete`
release.

## Purpose

The Statistical Evaluation phase consumes evidence produced by
earlier simulation, historical replay, portfolio-risk, stress,
and long-duration paper-soak phases.

Statistical analysis is evidence-only. It does not grant trading
authority or automatically select a strategy.

## Required Evidence Interfaces

- `python/paper_soak_fingerprint.py`
- `python/paper_soak_batch.py`
- `python/paper_soak_storage.py`
- `python/paper_soak_status.py`
- `python/paper_soak_health.py`
- `python/paper_soak_invariants.py`
- `python/paper_soak_ensemble.py`
- `python/market_regime_classifier.py`
- `python/portfolio_risk_manager.py`

## Phase 14 Architecture Boundary

Phase 14 may:

- calculate descriptive statistics
- calculate deterministic confidence intervals
- calculate effect sizes
- stratify evidence by regime or seed
- analyze distributions and drawdowns
- apply multiple-comparison corrections
- evaluate statistical robustness
- fingerprint and reconcile evidence
- persist statistical evidence

Phase 14 may not:

- connect wallets
- access private keys or seed phrases
- submit live orders
- use real money
- add leverage or borrowing
- automatically promote a Champion
- automatically roll back a Champion
- automatically select strategy parameters
- automatically authorize deployment

All statistical results are evidence for later human review.
