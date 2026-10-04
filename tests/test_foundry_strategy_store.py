import pytest
from python.foundry_strategy_store import upsert_strategy,transition_strategy,load_store

def test_strategy_store_lifecycle(tmp_path):
    p=tmp_path/'store.json'; upsert_strategy(p,'s',genome={'x':1},evidence_fingerprint='abc'); transition_strategy(p,'s','VALIDATION'); assert load_store(p)['strategies']['s']['status']=='VALIDATION'
    with pytest.raises(ValueError): transition_strategy(p,'s','QUALIFIED')


def test_strategy_store_corrupt_json_fails_safe(tmp_path):
    p=tmp_path/'store.json'
    p.write_text('{broken',encoding='utf-8')
    data=load_store(p)
    assert data['version']
    assert data['strategies']=={}


def test_strategy_store_wrong_shape_fails_safe(tmp_path):
    p=tmp_path/'store.json'
    p.write_text('[]',encoding='utf-8')
    data=load_store(p)
    assert data['strategies']=={}
