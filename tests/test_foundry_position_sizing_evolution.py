from python.foundry_position_sizing_evolution import evolve_position_size

def test_position_sizing_respects_liquidity_and_exposure():
    d=evolve_position_size(base_usd=200,setup_quality=1,liquidity_usd=10000,risk_score=0,max_liquidity_utilization_pct=1,max_total_exposure_usd=1000,current_exposure_usd=950)
    assert d.approved_usd==50 and d.liquidity_utilization_pct<=1
