import json
import pytest
from python.production_preflight import run_production_preflight, ProductionPreflightError

def seed(d):
    d.mkdir();
    (d/'paper_trade_history.json').write_text(json.dumps({'starting_balance':1000.0,'virtual_balance':900.0,'open_positions':[],'closed_trades':[]}))
    (d/'production_paper_epoch.json').write_text(json.dumps({'epoch_id':'e1','mode':'simulation_only','starting_balance_usd':1000.0,'automatic_champion_promotion_allowed':False,'validation_run_id':'v1'}))
    (d/'production_paper_rollover_state.json').write_text(json.dumps({'status':'COMPLETED','new_epoch_id':'e1'}))

def env(): return {'RAILWAY_ENVIRONMENT_NAME':'production','RAILWAY_VOLUME_MOUNT_PATH':'/data'}

def test_preflight_accepts_valid_simulation_epoch(tmp_path):
    d=tmp_path/'data'; seed(d); r=run_production_preflight(data_dir=d,environ=env(),enforce_railway_path=False); assert r['passed'] and r['epoch_id']=='e1'

def test_preflight_rejects_automatic_promotion(tmp_path):
    d=tmp_path/'data'; seed(d); x=json.loads((d/'production_paper_epoch.json').read_text()); x['automatic_champion_promotion_allowed']=True; (d/'production_paper_epoch.json').write_text(json.dumps(x))
    with pytest.raises(ProductionPreflightError): run_production_preflight(data_dir=d,environ=env(),enforce_railway_path=False)