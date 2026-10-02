from __future__ import annotations

import hashlib,json
from dataclasses import dataclass
from typing import Any,Iterable,Mapping
VERSION='phase24_foundry_sealed_forward_v1'
def _canon(x): return json.dumps(x,sort_keys=True,separators=(',',':'),default=str)
@dataclass(frozen=True)
class SealedEvidence:
    evidence_hash:str; opportunity_ids:tuple[str,...]; records:tuple[Mapping[str,Any],...]
def seal_forward_evidence(rows:Iterable[Mapping[str,Any]])->SealedEvidence:
    records=tuple(dict(r) for r in rows); ids=tuple(str(r.get('opportunity_id') or '') for r in records)
    if not records or any(not x for x in ids): raise ValueError('sealed evidence requires canonical opportunities')
    return SealedEvidence(hashlib.sha256(_canon(records).encode()).hexdigest(),ids,records)
def verify_seal(sealed:SealedEvidence)->bool: return sealed.evidence_hash==hashlib.sha256(_canon(sealed.records).encode()).hexdigest()
def assert_candidate_not_trained_on_seal(training_opportunity_ids:Iterable[str], sealed:SealedEvidence)->None:
    overlap=set(training_opportunity_ids)&set(sealed.opportunity_ids)
    if overlap: raise ValueError('sealed-forward evidence leaked into candidate creation/selection')
