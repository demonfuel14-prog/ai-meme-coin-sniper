from __future__ import annotations

import json,os,tempfile
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
from typing import Any,Mapping
VERSION='phase24_foundry_strategy_store_v1'
LIFECYCLE=('PROMISING','VALIDATION','SEALED_TESTING','QUALIFIED','REJECTED','ARCHIVED')
ALLOWED={'PROMISING':{'VALIDATION','REJECTED','ARCHIVED'},'VALIDATION':{'SEALED_TESTING','REJECTED','ARCHIVED'},'SEALED_TESTING':{'QUALIFIED','REJECTED','ARCHIVED'},'QUALIFIED':{'ARCHIVED'},'REJECTED':{'ARCHIVED'},'ARCHIVED':set()}
def load_store(path:Path)->dict[str,Any]:
    path=Path(path)
    if not path.exists(): return {'version':VERSION,'strategies':{}}
    try:
        data=json.loads(path.read_text(encoding='utf-8'))
    except (OSError,json.JSONDecodeError):
        return {'version':VERSION,'strategies':{}}
    if not isinstance(data,dict): return {'version':VERSION,'strategies':{}}
    if not isinstance(data.get('strategies'),dict): data['strategies']={}
    data.setdefault('version',VERSION)
    return data
def _write(path:Path,data:Mapping[str,Any]):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True); fd,tmp=tempfile.mkstemp(prefix=path.name+'.',dir=str(path.parent)); os.close(fd)
    try: Path(tmp).write_text(json.dumps(data,indent=2,sort_keys=True,default=str),encoding='utf-8'); os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
def upsert_strategy(path:Path, strategy_id:str, *, genome:Mapping[str,Any], evidence_fingerprint:str, status:str='PROMISING', qualification:Mapping[str,Any]|None=None)->dict[str,Any]:
    if status not in LIFECYCLE: raise ValueError('invalid lifecycle status')
    data=load_store(path); old=data['strategies'].get(strategy_id); created=(old or {}).get('created_at') or datetime.now(timezone.utc).isoformat(); rec={'strategy_id':strategy_id,'status':status,'genome':deepcopy(dict(genome)),'evidence_fingerprint':evidence_fingerprint,'qualification':deepcopy(dict(qualification or {})),'created_at':created,'updated_at':datetime.now(timezone.utc).isoformat()};
    # Preserve measured evidence across candidate refresh/upsert cycles. The
    # evaluator owns this field; re-seeding the same ruleset must never erase
    # already observed trades and turn Strategy HQ metrics back into zeros.
    if old and isinstance(old.get('performance'), Mapping):
        rec['performance']=deepcopy(dict(old['performance']))
    data['strategies'][strategy_id]=rec; _write(path,data); return rec
def transition_strategy(path:Path,strategy_id:str,new_status:str)->dict[str,Any]:
    data=load_store(path); rec=data['strategies'].get(strategy_id)
    if not rec: raise KeyError(strategy_id)
    if new_status not in ALLOWED.get(rec['status'],set()): raise ValueError(f"invalid lifecycle transition {rec['status']} -> {new_status}")
    rec['status']=new_status; rec['updated_at']=datetime.now(timezone.utc).isoformat(); _write(path,data); return deepcopy(rec)
