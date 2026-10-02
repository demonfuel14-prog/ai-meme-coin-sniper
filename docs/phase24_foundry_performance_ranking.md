# Phase 24 Foundry — Strategy Performance Metrics + Profitability-First Ranking

Foundation Step 10 adds the canonical research-performance layer above counterfactual execution.

## Purpose

The Foundry ranks strategies by validated after-fee economics rather than cosmetic win rate. The engine reports independent canonical Opportunities, executed trades, after-fee net P/L, expectancy, profit factor, mean return, return volatility, maximum drawdown, positive-period consistency, and explicit ranking-gate failures.

## Correlated-evidence rule

Many strategy decisions or exit variants can be evaluated against the same underlying market Opportunity. Those are useful correlated outcomes, but they do not become new independent market observations. Independent sample size is counted from unique canonical `opportunity_id` values. Duplicate outcome identities are deduplicated; conflicting duplicates are rejected.

## Profitability-first ordering

Eligibility is evaluated before ranking. The ordering then prioritizes positive after-fee expectancy and profit factor, with total net P/L, drawdown, consistency, volatility, evidence depth, and finally win rate as supporting diagnostics. A high win-rate strategy with negative expectancy must not outrank a genuinely profitable strategy merely because its win rate looks better.

## Paired comparisons

Candidate-vs-candidate or candidate-vs-Champion comparisons use only shared canonical Opportunities when calculating paired P/L deltas. This preserves same-evidence comparisons and prevents unrelated samples from being treated as paired evidence.

## Safety

This module is research-only. It has no automatic production-promotion authority, Champion mutation authority, paper-history mutation authority, wallet authority, or real-money execution authority. It does not change production strategy selection.
