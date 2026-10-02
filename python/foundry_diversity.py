from __future__ import annotations

from typing import Iterable
from python.foundry_strategy_genome import StrategyGenomeV2,canonical_genome_payload,genome_fingerprint
VERSION='phase24_foundry_diversity_v1'
def genome_distance(a:StrategyGenomeV2,b:StrategyGenomeV2)->float:
    pa=canonical_genome_payload(a); pb=canonical_genome_payload(b)
    def flat(x,p=''):
        out={}
        if isinstance(x,dict):
            for k,v in x.items(): out.update(flat(v,p+'.'+k if p else k))
        elif isinstance(x,(list,tuple)):
            for i,v in enumerate(x): out.update(flat(v,f'{p}[{i}]'))
        else: out[p]=x
        return out
    fa,fb=flat(pa),flat(pb); keys=set(fa)|set(fb)
    return 0.0 if not keys else sum(fa.get(k)!=fb.get(k) for k in keys)/len(keys)
def novelty_scores(genomes:Iterable[StrategyGenomeV2])->dict[str,float]:
    rows=list(genomes); out={}
    for i,g in enumerate(rows):
        others=[genome_distance(g,h) for j,h in enumerate(rows) if i!=j]; out[genome_fingerprint(g)]=sum(others)/len(others) if others else 1.0
    return out
def preserve_diversity(genomes:Iterable[StrategyGenomeV2], *, limit:int=512)->tuple[StrategyGenomeV2,...]:
    unique={genome_fingerprint(g):g for g in genomes}; scores=novelty_scores(unique.values()); ordered=sorted(unique.values(),key=lambda g:(scores[genome_fingerprint(g)],genome_fingerprint(g)),reverse=True); return tuple(ordered[:limit])
