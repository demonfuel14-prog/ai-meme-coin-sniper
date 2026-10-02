from __future__ import annotations

from typing import Any,Mapping
from python.foundry_strategy_genome import StrategyGenomeV2,evolve_parameters
VERSION='phase24_foundry_entry_evolution_v1'
ENTRY_PREFIXES=('entry.','momentum.','liquidity.','risk.','regime.')
def evolve_entry_strategy(genome:StrategyGenomeV2, changes:Mapping[str,Any])->StrategyGenomeV2:
    invalid=[p for p in changes if not p.startswith(ENTRY_PREFIXES)]
    if invalid: raise ValueError('entry evolution cannot mutate sizing, exit, portfolio, or execution fields')
    return evolve_parameters(genome,changes)
def entry_evolution_manifest(): return {'version':VERSION,'enter_wait_reject':True,'mtf_momentum':True,'liquidity_and_risk':True,'production_authority':False}
