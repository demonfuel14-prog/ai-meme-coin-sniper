from __future__ import annotations

from dataclasses import dataclass,asdict
from typing import Iterable,Mapping,Any
VERSION='phase24_foundry_ablation_v1'
@dataclass(frozen=True)
class AblationResult:
    component:str; baseline_expectancy:float; ablated_expectancy:float; contribution_usd:float; keep:bool
    def to_dict(self): return asdict(self)
def analyze_ablations(baseline_expectancy:float, variants:Iterable[Mapping[str,Any]], *, min_contribution_usd:float=0.0)->list[AblationResult]:
    out=[]
    for v in variants:
        e=float(v['expectancy_usd']); c=float(baseline_expectancy)-e; out.append(AblationResult(str(v['component']),float(baseline_expectancy),e,c,c>min_contribution_usd))
    return sorted(out,key=lambda x:(x.contribution_usd,x.component),reverse=True)
def complexity_adjusted_score(expectancy_usd:float, active_rules:int, *, penalty_per_rule:float=0.02)->float: return float(expectancy_usd)-max(0,int(active_rules))*float(penalty_per_rule)
