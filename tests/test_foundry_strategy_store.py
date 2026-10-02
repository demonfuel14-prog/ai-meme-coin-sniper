import pytest
from python.foundry_strategy_store import upsert_strategy,transition_strategy,load_store

def test_strategy_store_lifecycle(tmp_path):
    p=tmp_path/'store.json'; upsert_strategy(p,'s',genome={'x':1},evidence_fingerprint='abc'); transition_strategy(p,'s','VALIDATION'); assert load_store(p)['strategies']['s']['status']=='VALIDATION'
    with pytest.raises(ValueError): transition_strategy(p,'s','QUALIFIED')
