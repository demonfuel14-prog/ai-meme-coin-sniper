from python.foundry_regime_router import build_regime_routes,route_strategy

def test_regime_router_selects_by_context():
    rows=[{'regime':'TRENDING','strategy_id':'a','net_pnl_usd':2} for _ in range(5)]+[{'regime':'TRENDING','strategy_id':'b','net_pnl_usd':1} for _ in range(5)]
    routes=build_regime_routes(rows); assert route_strategy('TRENDING',routes,'x')=='a' and route_strategy('CHOPPY',routes,'x')=='x'
