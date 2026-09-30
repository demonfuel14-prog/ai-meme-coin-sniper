import json
from python.production_shutdown import *

def test_shutdown_event_and_atomic_checkpoint(tmp_path):
    reset_shutdown_for_tests(); assert not shutdown_requested(); request_shutdown('test'); assert shutdown_requested() and shutdown_reason()=='test'
    p=write_shutdown_checkpoint(tmp_path, reason='test', identity={'epoch_id':'e1'})
    data=json.loads(p.read_text()); assert data['reason']=='test' and data['identity']['epoch_id']=='e1'
    reset_shutdown_for_tests()