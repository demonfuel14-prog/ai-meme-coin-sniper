from __future__ import annotations

from dataclasses import dataclass,asdict
from typing import Any,Callable,Iterable,Mapping
VERSION='phase24_foundry_historical_replay_v1'
@dataclass(frozen=True)
class ReplayRecord:
    timestamp:str; opportunity_id:str; strategy_id:str; action:str; net_pnl_usd:float|None; correlation_group_id:str|None=None
    def to_dict(self): return asdict(self)
def chronological_replay(opportunities:Iterable[Mapping[str,Any]], strategy_ids:Iterable[str], evaluator:Callable[[str,Mapping[str,Any]],Mapping[str,Any]], executor:Callable[[str,Mapping[str,Any],Mapping[str,Any]],Mapping[str,Any]|None])->list[ReplayRecord]:
    ordered=sorted(list(opportunities),key=lambda x:(str(x.get('decision_time') or x.get('timestamp') or ''),str(x.get('opportunity_id') or ''))); out=[]
    for opp in ordered:
        oid=str(opp.get('opportunity_id') or ''); ts=str(opp.get('decision_time') or opp.get('timestamp') or '')
        if not oid or not ts: raise ValueError('chronological replay requires timestamp and opportunity_id')
        for sid in strategy_ids:
            d=dict(evaluator(sid,opp)); action=str(d.get('action') or d.get('decision') or 'REJECT').upper(); result=executor(sid,opp,d) if action=='ENTER' else None; pnl=None if result is None else result.get('net_pnl_usd')
            out.append(ReplayRecord(ts,oid,sid,action,None if pnl is None else float(pnl),opp.get('correlation_group_id')))
    return out
def replay_manifest(): return {'version':VERSION,'chronological':True,'leakage_safe':True,'canonical_opportunity_unit':True,'realistic_execution_required':True}
