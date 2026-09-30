import json
from python.production_readiness import build_production_readiness

def test_readiness_aggregates_safety_status(tmp_path):
    d=tmp_path/'data'; d.mkdir();
    (d/'paper_trade_history.json').write_text(json.dumps({'starting_balance':1000.0,'virtual_balance':1000,'open_positions':[],'closed_trades':[]}))
    (d/'production_paper_epoch.json').write_text(json.dumps({'epoch_id':'e1','mode':'simulation_only','starting_balance_usd':1000.0,'automatic_champion_promotion_allowed':False,'validation_run_id':'v1'}))
    (d/'production_paper_rollover_state.json').write_text(json.dumps({'status':'COMPLETED','new_epoch_id':'e1'}))
    r=build_production_readiness(data_dir=d,runtime_state={'consecutive_scan_failures':0},scan_interval_seconds=60,environ={},verify_archive=False); assert r['simulation_only'] and not r['automatic_champion_promotion_allowed'] and not r['real_money_execution_allowed']