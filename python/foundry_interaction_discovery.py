from __future__ import annotations

from dataclasses import dataclass,asdict
from itertools import combinations
from typing import Any,Iterable,Mapping
VERSION='phase24_foundry_interaction_discovery_v1'
@dataclass(frozen=True)
class InteractionResult:
    feature_a:str; feature_b:str; samples:int; mean_pnl_usd:float; baseline_pnl_usd:float; lift_usd:float
    def to_dict(self): return asdict(self)

def discover_interactions(rows:Iterable[Mapping[str,Any]], feature_names:Iterable[str], *, min_samples:int=3)->list[InteractionResult]:
    data=list(rows); pnls=[float(r['net_pnl_usd']) for r in data if r.get('net_pnl_usd') is not None]; baseline=sum(pnls)/len(pnls) if pnls else 0.0; out=[]
    for a,b in combinations(tuple(feature_names),2):
        selected=[r for r in data if bool(r.get(a)) and bool(r.get(b)) and r.get('net_pnl_usd') is not None]
        if len(selected)<min_samples: continue
        mean=sum(float(r['net_pnl_usd']) for r in selected)/len(selected); out.append(InteractionResult(a,b,len(selected),mean,baseline,mean-baseline))
    return sorted(out,key=lambda x:(x.lift_usd,x.samples,x.feature_a,x.feature_b),reverse=True)
