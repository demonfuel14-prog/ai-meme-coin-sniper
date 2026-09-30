import json
from python.production_identity import build_deployment_identity

def test_identity_binds_deployment_and_epoch(tmp_path):
    (tmp_path/'production_paper_epoch.json').write_text(json.dumps({'epoch_id':'e1','code_revision':'deadbeef','validation_run_id':'v1','mode':'simulation_only','automatic_champion_promotion_allowed':False}))
    r=build_deployment_identity(tmp_path,environ={'RAILWAY_GIT_COMMIT_SHA':'cafebabe','RAILWAY_GIT_BRANCH':'main'}); assert r['git_commit']=='cafebabe' and r['epoch_id']=='e1' and r['simulation_only']