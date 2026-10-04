from __future__ import annotations

from dataclasses import dataclass,asdict
from typing import Any,Mapping
VERSION='phase24_foundry_qualification_v1'
@dataclass(frozen=True)
class Qualification:
    strategy_id:str; qualified:bool; failures:tuple[str,...]; score:float
    def to_dict(self): return asdict(self)
def qualify_strategy(strategy_id:str, evidence:Mapping[str,Any])->Qualification:
    failures=[]
    checks=(('expectancy_usd',lambda x:x>0,'non_positive_expectancy'),('profit_factor',lambda x:x>=1.1,'profit_factor'),('max_drawdown_pct',lambda x:x<=30,'drawdown'),('consistency_score',lambda x:x>=0.5,'consistency'),('independent_opportunities',lambda x:x>=30,'sample_independence'),('walk_forward_pass_rate',lambda x:x>=0.6,'walk_forward'),('sealed_forward_pass',lambda x:bool(x),'sealed_forward'),('stress_pass_rate',lambda x:x>=0.75,'stress'),('parameter_robustness',lambda x:x>=0.6,'parameter_robustness'))
    for key,fn,label in checks:
        try: ok=fn(evidence.get(key))
        except Exception: ok=False
        if not ok: failures.append(label)
    # Profit factor can be infinite when no measured losses exist. Persisted
    # JSON normalizes that to a large sentinel (999999), which must not
    # dominate the human-facing qualification score. The actual PF gate above
    # remains unchanged; only the score contribution is bounded.
    pf_for_score=float(evidence.get('profit_factor') or 0)
    if pf_for_score > 10.0: pf_for_score=10.0
    score=(float(evidence.get('expectancy_usd') or 0)*2 + pf_for_score + float(evidence.get('consistency_score') or 0) - float(evidence.get('max_drawdown_pct') or 0)/100)
    return Qualification(strategy_id,not failures,tuple(failures),score)
