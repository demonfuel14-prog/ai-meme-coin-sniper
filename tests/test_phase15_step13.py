from python.production_health import build_production_health

def test_health_requires_safety_and_scan_failure_limit():
    base={'simulation_only':True,'automatic_champion_promotion_allowed':False,'passed':True}
    r=build_production_health(runtime_state={'consecutive_scan_failures':0},preflight=base,freshness={'status':'FRESH'},storage={'healthy':True}); assert r['ready']
    r=build_production_health(runtime_state={'consecutive_scan_failures':3},preflight=base,freshness={'status':'FRESH'},storage={'healthy':True}); assert not r['ready']