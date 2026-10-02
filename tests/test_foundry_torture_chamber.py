from python.foundry_torture_chamber import run_torture_chamber

def test_torture_chamber_rejects_fragile_strategy():
    r=run_torture_chamber(lambda s:{'expectancy_usd':-1 if s['name']=='fees_x2' else 1,'max_drawdown_pct':10}); assert any(not x.passed for x in r)
