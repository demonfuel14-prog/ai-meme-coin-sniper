# Phase 24 Autonomous Strategy Foundry

## Foundation Step 7 ? Research Swarm + Specialist Island Populations

Step 7 creates the first bounded active research population for the
Autonomous Strategy Foundry.

It uses the complete Strategy Genome V2 from Step 6.

This is a research-population layer only.

It does not promote strategies, change the Production Champion, rewrite
paper history, access a wallet, or execute real-money trades.

## Active research population

The default swarm contains 240 active Strategy Genome V2 candidates.

The active population is distributed across 15 specialist islands.

At the default population size, each island receives 16 candidates.

The active population has an explicit ceiling of 512 candidates.

Active compute is therefore bounded.

The Foundry does not have a fixed lifetime experiment-count shutdown.
Later orchestration may continue producing new generations while keeping
the simultaneous active population bounded.

## Simulated research capacity

The Foundry uses unlimited simulated research capacity.

This does not mean unrealistic trade sizing.

Every candidate remains subject to the Strategy Genome V2 execution
contract, including fees, slippage, latency, liquidity utilization,
position sizing, and minimum after-cost edge.

## Specialist islands

The Step 7 islands are:

1. baseline
2. momentum
3. breakout
4. pullback
5. liquidity
6. high confirmation
7. regime adaptive
8. low-frequency / high-quality
9. aggressive momentum
10. conservative risk
11. dynamic sizing
12. adaptive exit
13. fixed-vs-trailing
14. hybrid exit
15. novelty

These islands preserve competing research hypotheses instead of allowing
one early family to erase all diversity.

## Fixed versus trailing research

The dedicated fixed-vs-trailing island maintains complete strategies
using:

- fixed TP/SL;
- trailing profit;
- trailing stop;
- hybrid fixed/trailing management.

No architecture is declared superior by construction.

Later evaluation must compare them using the same canonical underlying
market Opportunities whenever possible.

## Adaptive exit research

The adaptive-exit island can search:

- trailing profit;
- trailing stop;
- break-even;
- partial exits;
- dynamic exits;
- momentum exits;
- liquidity exits;
- time exits.

The hybrid island separately preserves hybrid-management research.

## Candidate identity

Every active candidate contains:

- candidate ID;
- specialist island;
- specialist family;
- generation;
- slot;
- global research ordinal;
- seed-parent fingerprint;
- deterministic complete-ruleset fingerprint;
- complete Strategy Genome V2.

Strategy display names do not determine ruleset identity.

Duplicate active ruleset fingerprints are rejected.

## Evidence independence

Candidate count is not evidence count.

If all 240 candidates evaluate one canonical market Opportunity, that is
still one independent market Opportunity with many correlated strategy
decisions.

Step 7 therefore cannot inflate the Foundry's independent sample count.

The Evidence Lake and Opportunity reconstruction layers remain
authoritative for evidence independence.

## Production boundary

All islands and all candidates are research-only.

Automatic Production Champion promotion remains disabled.

Champion mutation authority is absent.

Paper-history mutation authority is absent.

Wallet authority is absent.

Real-money execution authority is absent.

A future qualified Foundry strategy may only reach production paper
through the deliberate manual Strategy Headquarters activation workflow.

## Next step

Foundation Step 8 builds the canonical candidate evaluation engine.

That engine will connect the Step 7 research swarm to canonical
Opportunities and Unified Intelligence Contexts while preserving
correlated-evidence accounting and after-fee evaluation.
