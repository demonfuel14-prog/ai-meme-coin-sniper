from python.foundry_strategy_store import upsert_strategy
from python.foundry_strategy_hq import build_strategy_hq_snapshot

def test_strategy_hq_exposes_foundry_sections(tmp_path):
    p=tmp_path/'s.json'; upsert_strategy(p,'x',genome={'a':1},evidence_fingerprint='e'); d=build_strategy_hq_snapshot(p); assert d['strategy_count']==1 and 'Strategy Store' in d['sections'] and d['automatic_champion_switching'] is False
