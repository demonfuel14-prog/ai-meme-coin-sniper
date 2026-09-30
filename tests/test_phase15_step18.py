import json
from python.production_recovery_soak import run_read_only_recovery_soak

def test_recovery_soak_is_read_only(tmp_path):
    d=tmp_path/'data'; d.mkdir();
    (d/'paper_trade_history.json').write_text(json.dumps({'starting_balance':1000.0,'virtual_balance':900,'open_positions':[],'closed_trades':[]}))
    (d/'production_paper_epoch.json').write_text(json.dumps({'epoch_id':'e1','mode':'simulation_only','starting_balance_usd':1000.0,'automatic_champion_promotion_allowed':False,'validation_run_id':'v1'}))
    (d/'production_paper_rollover_state.json').write_text(json.dumps({'status':'COMPLETED','new_epoch_id':'e1'}))
    env={'RAILWAY_ENVIRONMENT_NAME':'production','RAILWAY_VOLUME_MOUNT_PATH':'/data'}
    r=run_read_only_recovery_soak(data_dir=d,environ=env,iterations=20,enforce_railway_path=False); assert r['passed'] and r['state_unchanged'] and r['iterations']==20