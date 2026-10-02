from __future__ import annotations

import hashlib,json,os,tempfile
from datetime import datetime,timezone
from pathlib import Path
from typing import Any,Iterable,Mapping
from python.foundry_strategy_store import load_store
VERSION='phase24_foundry_champion_control_v1'
CONFIRMATION='USE THIS STRATEGY'
def _canon(x): return json.dumps(x,sort_keys=True,separators=(',',':'),default=str)
def _atomic(path:Path,data:Mapping[str,Any]):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True); fd,tmp=tempfile.mkstemp(prefix=path.name+'.',dir=str(path.parent)); os.close(fd)
    try: Path(tmp).write_text(json.dumps(data,indent=2,sort_keys=True,default=str),encoding='utf-8'); os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
def view_complete_strategy(store_path:Path,strategy_id:str)->dict[str,Any]:
    rec=load_store(store_path).get('strategies',{}).get(strategy_id)
    if not rec: raise KeyError(strategy_id)
    return rec
def compare_with_current_champion(candidate:Mapping[str,Any], current:Mapping[str,Any])->dict[str,Any]:
    cq=candidate.get('qualification') or {}; pq=current.get('qualification') or {}
    return {'candidate_strategy_id':candidate.get('strategy_id'),'current_strategy_id':current.get('strategy_id'),'score_delta':float(cq.get('score') or 0)-float(pq.get('score') or 0),'candidate_status':candidate.get('status'),'manual_decision_required':True}
def activate_foundry_champion(*,store_path:Path,strategy_id:str,activation_path:Path,password_ok:bool,confirmation:str)->dict[str,Any]:
    if password_ok is not True: raise PermissionError('password authorization required')
    if confirmation != CONFIRMATION: raise ValueError(f'exact confirmation required: {CONFIRMATION}')
    rec=view_complete_strategy(store_path,strategy_id)
    if rec.get('status')!='QUALIFIED': raise ValueError('only QUALIFIED strategies may be activated')
    old=None
    if Path(activation_path).exists(): old=json.loads(Path(activation_path).read_text(encoding='utf-8'))
    manifest={'version':VERSION,'activation_id':'foundry_activation_'+hashlib.sha256((strategy_id+datetime.now(timezone.utc).isoformat()).encode()).hexdigest()[:16],'strategy_id':strategy_id,'activated_at':datetime.now(timezone.utc).isoformat(),'strategy':rec,'previous_activation':old,'manual_confirmation':True,'automatic_switch':False,'production_runtime_connected':False}
    _atomic(activation_path,manifest); return manifest
def rollback_foundry_champion(*,activation_path:Path,password_ok:bool,confirmation:str)->dict[str,Any]:
    if password_ok is not True or confirmation!='ROLLBACK': raise PermissionError('manual rollback authorization required')
    path=Path(activation_path); current=json.loads(path.read_text(encoding='utf-8')); previous=current.get('previous_activation')
    if not previous: raise ValueError('no rollback point available')
    _atomic(path,previous); return previous
def monitor_champion_decay(recent:Iterable[float], baseline:Iterable[float], *, decay_ratio:float=0.7)->dict[str,Any]:
    r=list(map(float,recent)); b=list(map(float,baseline)); rm=sum(r)/len(r) if r else 0.0; bm=sum(b)/len(b) if b else 0.0; ratio=(rm/bm) if bm>0 else (1.0 if rm>=bm else 0.0)
    return {'recent_expectancy_usd':rm,'baseline_expectancy_usd':bm,'retention_ratio':ratio,'decay_detected':bool(b and ratio<decay_ratio),'recommend_replacement_review':bool(b and ratio<decay_ratio),'automatic_switch':False}
