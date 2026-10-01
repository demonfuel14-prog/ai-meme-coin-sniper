# Phase 24 Foundry — Foundation Step 9
## Counterfactual Execution + Outcome Evaluation

Step 9 converts Step 8 candidate decisions into **research-only counterfactual outcomes** on a shared canonical market path.

### Scientific accounting boundary

A strategy outcome is not a new market observation. If 240 strategies replay four exit systems against one Opportunity, the Foundry may produce 960 counterfactual outcomes, but the underlying independent market-opportunity count remains **one**. This preserves the Step 2/4/8 correlated-evidence contract.

### Execution realism

Every ENTER replay uses deterministic, explicit execution assumptions:
- trading fees,
- network fees,
- adverse slippage,
- liquidity capacity,
- partial fills when requested size exceeds allowed liquidity utilization,
- execution latency with bounded adverse movement,
- rejection below minimum executable liquidity.

The default assumptions match the project's existing simulated-execution baseline: 0.3% trading fee, $0.01 network fee, 0.5% base slippage, 5% maximum slippage, $5,000 minimum liquidity, 2% maximum liquidity utilization, and deterministic latency modeling.

No strategy is allowed to manufacture profitability by silently choosing free execution.

### Exit replay

The engine supports all ten Strategy Genome V2 exit architectures:
1. fixed TP/SL
2. trailing profit
3. trailing stop
4. hybrid fixed + trailing
5. break-even
6. partial exit
7. dynamic exit
8. momentum exit
9. liquidity exit
10. time exit

Fixed, trailing, and hybrid systems can replay the **same entry, same Opportunity, same market path, and same execution assumptions**. No exit architecture is declared superior by construction. Later Foundry stages must determine conditional performance from evidence.

### Outcome evidence

Each outcome records deterministic identity, Opportunity/correlation/evaluation/ruleset identity, exit architecture, entry/exit execution evidence, fees, realized after-cost P/L and return, MFE, MAE, bars held, partial exits, path fingerprint, and execution-assumption fingerprint.

WAIT and REJECT decisions do not fabricate trades or P/L.

### Safety

This module is research-only. It has:
- no automatic production-promotion authority,
- no Champion mutation authority,
- no paper-history mutation authority,
- no wallet authority,
- no real-money execution authority.

Step 9 does not push, deploy, restart Railway, reset the paper account, or change `strategy_16`.
