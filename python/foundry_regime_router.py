from __future__ import annotations

from dataclasses import dataclass,asdict
from typing import Iterable,Mapping,Any
VERSION='phase24_foundry_regime_router_v1'
@dataclass(frozen=True)
class Route:
    regime:str; strategy_id:str; expectancy_usd:float; samples:int
    def to_dict(self): return asdict(self)
def build_regime_routes(rows:Iterable[Mapping[str,Any]], *, min_samples:int=5)->dict[str,Route]:
    groups={}
    for r in rows:
        key=(str(r.get('regime') or 'UNKNOWN').upper(),str(r.get('strategy_id') or ''))
        if key[1] and r.get('net_pnl_usd') is not None: groups.setdefault(key,[]).append(float(r['net_pnl_usd']))
    routes={}
    for (regime,sid),vals in groups.items():
        if len(vals)<min_samples: continue
        route=Route(regime,sid,sum(vals)/len(vals),len(vals)); old=routes.get(regime)
        if old is None or (route.expectancy_usd,route.samples,route.strategy_id)>(old.expectancy_usd,old.samples,old.strategy_id): routes[regime]=route
    return routes
def route_strategy(regime:str,routes:Mapping[str,Route],fallback_strategy_id:str)->str: return routes.get(str(regime).upper(),Route(str(regime).upper(),fallback_strategy_id,0,0)).strategy_id
