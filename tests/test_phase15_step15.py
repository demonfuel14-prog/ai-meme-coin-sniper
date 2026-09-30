from python.production_telemetry import collect_runtime_telemetry

def test_telemetry_reports_volume_and_tracked_files(tmp_path):
    (tmp_path/'paper_trade_history.json').write_text('{}'); r=collect_runtime_telemetry(tmp_path); assert r['volume_total_bytes']>0 and r['volume_free_bytes']>=0 and r['tracked_file_bytes']['paper_trade_history.json']==2