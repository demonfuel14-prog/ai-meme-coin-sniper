from __future__ import annotations

from dataclasses import dataclass,asdict
from typing import Any,Iterable,Mapping
VERSION='phase24_foundry_walk_forward_v1'
@dataclass(frozen=True)
class WalkForwardFold:
    fold:int; train:tuple[Mapping[str,Any],...]; validate:tuple[Mapping[str,Any],...]

def build_walk_forward_folds(rows:Iterable[Mapping[str,Any]], *, min_train:int, validation_size:int)->tuple[WalkForwardFold,...]:
    data=sorted(list(rows),key=lambda r:(str(r.get('timestamp') or r.get('decision_time') or ''),str(r.get('opportunity_id') or '')))
    if min_train<1 or validation_size<1: raise ValueError('positive window sizes required')
    out=[]; start=min_train; fold=0
    while start < len(data):
        val=tuple(data[start:start+validation_size])
        if not val: break
        out.append(WalkForwardFold(fold,tuple(data[:start]),val)); fold+=1; start+=validation_size
    return tuple(out)
def validate_no_walk_forward_leakage(folds:Iterable[WalkForwardFold])->bool:
    for f in folds:
        if f.train and f.validate:
            if max(str(x.get('timestamp') or x.get('decision_time') or '') for x in f.train) > min(str(x.get('timestamp') or x.get('decision_time') or '') for x in f.validate): return False
    return True
