from datetime import datetime, timezone, timedelta
from python.production_freshness import evaluate_scanner_freshness

def test_freshness_transitions():
    now=datetime(2026,9,30,tzinfo=timezone.utc)
    recent=(now-timedelta(seconds=60)).isoformat(); old=(now-timedelta(seconds=700)).isoformat()
    assert evaluate_scanner_freshness({'last_scan_success_at':recent},scan_interval_seconds=60,now=now)['status']=='FRESH'
    assert evaluate_scanner_freshness({'last_scan_success_at':old},scan_interval_seconds=60,now=now)['status']=='STALE'
    assert evaluate_scanner_freshness({'consecutive_scan_failures':0},scan_interval_seconds=60,now=now)['status']=='STARTING'