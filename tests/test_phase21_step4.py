from python.phase21_overnight_research import normalize
def test_step4():
 r=normalize({"realized_pnl_usd":5,"liquidity_at_entry":20000},0); assert r and r.win and r.liquidity==20000