import json
import pytest
from python.production_storage_integrity import verify_production_storage, ProductionStorageIntegrityError

def seed(d):
    d.mkdir();
    for name,obj in [('paper_trade_history.json',{'starting_balance':1000}),('production_paper_epoch.json',{'epoch_id':'e'}),('production_paper_rollover_state.json',{'status':'COMPLETED'})]: (d/name).write_text(json.dumps(obj))

def test_storage_integrity_validates_required_json(tmp_path):
    d=tmp_path/'d'; seed(d); r=verify_production_storage(d,verify_archive=False); assert r['required_files_present'] and r['total_bytes']>0

def test_storage_integrity_rejects_corrupt_json(tmp_path):
    d=tmp_path/'d'; seed(d); (d/'paper_trade_history.json').write_text('{')
    with pytest.raises(ProductionStorageIntegrityError): verify_production_storage(d,verify_archive=False)