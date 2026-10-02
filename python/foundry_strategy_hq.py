from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any
from python.foundry_strategy_store import load_store
from python.foundry_strategy_genome import build_search_space_registry
VERSION='phase24_foundry_strategy_hq_v1'
def build_strategy_hq_snapshot(store_path:Path|str|None=None)->dict[str,Any]:
    if store_path is None:
        try:
            from python.storage_paths import data_path
            store_path=data_path('foundry_strategy_store.json')
        except Exception:
            store_path=Path('data/foundry_strategy_store.json')
    data=load_store(Path(store_path)); strategies=list(data.get('strategies',{}).values()); counts=Counter(str(x.get('status') or 'UNKNOWN') for x in strategies); qualified=[x for x in strategies if x.get('status')=='QUALIFIED']; qualified.sort(key=lambda x:(float((x.get('qualification') or {}).get('score') or 0),x.get('strategy_id','')),reverse=True)
    return {'version':VERSION,'status':'READY','research_only':True,'automatic_champion_switching':False,'strategy_count':len(strategies),'evolvable_variable_count':len(build_search_space_registry().dimensions),'lifecycle_counts':dict(counts),'top_discoveries':qualified[:10],'sections':['Foundry Command Center','Research Labs','Top Discoveries','Champion vs Candidates','Exit Intelligence Lab','Market & Coin Intelligence','Strategy Store','Research Evidence','System Health'],'phase23_historical_evidence_preserved':True}
