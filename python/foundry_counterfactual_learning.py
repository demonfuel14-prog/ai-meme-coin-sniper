from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any, Iterable, Mapping
VERSION='phase24_foundry_counterfactual_learning_v1'
VALID_ACTIONS={'ENTER','WAIT','REJECT'}
@dataclass(frozen=True)
class DecisionLearningRecord:
    strategy_id:str; opportunity_id:str; action:str; actual_pnl_usd:float|None; enter_counterfactual_pnl_usd:float|None; mfe_pct:float|None; mae_pct:float|None; avoided_loss:bool; missed_winner:bool; correlation_group_id:str|None=None
    def to_dict(self): return asdict(self)

def build_learning_record(decision:Mapping[str,Any], outcome:Mapping[str,Any]|None=None, *, enter_counterfactual:Mapping[str,Any]|None=None)->DecisionLearningRecord:
    action=str(decision.get('action') or decision.get('decision') or '').upper()
    if action not in VALID_ACTIONS: raise ValueError('action must be ENTER, WAIT, or REJECT')
    oid=str(decision.get('opportunity_id') or '')
    if not oid: raise ValueError('canonical opportunity_id required')
    actual=None if outcome is None else outcome.get('net_pnl_usd',outcome.get('realized_pnl_usd'))
    cf=None if enter_counterfactual is None else enter_counterfactual.get('net_pnl_usd',enter_counterfactual.get('realized_pnl_usd'))
    mfe=None if enter_counterfactual is None else enter_counterfactual.get('mfe_pct')
    mae=None if enter_counterfactual is None else enter_counterfactual.get('mae_pct')
    return DecisionLearningRecord(str(decision.get('strategy_id') or decision.get('candidate_id') or 'unknown'),oid,action,None if actual is None else float(actual),None if cf is None else float(cf),None if mfe is None else float(mfe),None if mae is None else float(mae),action!='ENTER' and cf is not None and float(cf)<0,action!='ENTER' and cf is not None and float(cf)>0,decision.get('correlation_group_id'))

def summarize_decision_learning(records:Iterable[DecisionLearningRecord])->dict[str,Any]:
    rows=list(records); opps={r.opportunity_id for r in rows}
    return {'records':len(rows),'independent_opportunities':len(opps),'enter':sum(r.action=='ENTER' for r in rows),'wait':sum(r.action=='WAIT' for r in rows),'reject':sum(r.action=='REJECT' for r in rows),'missed_winners':sum(r.missed_winner for r in rows),'avoided_losses':sum(r.avoided_loss for r in rows),'counterfactuals_are_independent_samples':False}
