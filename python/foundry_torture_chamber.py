from __future__ import annotations

from dataclasses import dataclass,asdict
from typing import Any,Callable,Iterable,Mapping
VERSION='phase24_foundry_torture_chamber_v1'
DEFAULT_SCENARIOS=(
 {'name':'fees_x2','fee_multiplier':2.0,'slippage_multiplier':1.0,'latency_multiplier':1.0,'fill_multiplier':1.0},
 {'name':'slippage_x2','fee_multiplier':1.0,'slippage_multiplier':2.0,'latency_multiplier':1.0,'fill_multiplier':1.0},
 {'name':'latency_x2','fee_multiplier':1.0,'slippage_multiplier':1.0,'latency_multiplier':2.0,'fill_multiplier':1.0},
 {'name':'poor_fills','fee_multiplier':1.0,'slippage_multiplier':1.0,'latency_multiplier':1.0,'fill_multiplier':0.7},
)
@dataclass(frozen=True)
class StressResult:
    scenario:str; expectancy_usd:float; max_drawdown_pct:float; passed:bool
    def to_dict(self): return asdict(self)
def run_torture_chamber(evaluate:Callable[[Mapping[str,Any]],Mapping[str,Any]], scenarios:Iterable[Mapping[str,Any]]=DEFAULT_SCENARIOS, *, min_expectancy_usd:float=0.0,max_drawdown_pct:float=35.0)->list[StressResult]:
    out=[]
    for s in scenarios:
        r=evaluate(s); e=float(r.get('expectancy_usd') or 0); d=float(r.get('max_drawdown_pct') or 0); out.append(StressResult(str(s['name']),e,d,e>min_expectancy_usd and d<=max_drawdown_pct))
    return out
