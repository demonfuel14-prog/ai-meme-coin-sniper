from python.foundry_interaction_discovery import discover_interactions

def test_interaction_discovery_finds_joint_lift():
    rows=[{'m':1,'l':1,'net_pnl_usd':5},{'m':1,'l':1,'net_pnl_usd':4},{'m':1,'l':1,'net_pnl_usd':6},{'m':0,'l':1,'net_pnl_usd':-3}]
    r=discover_interactions(rows,['m','l']); assert r and r[0].samples==3 and r[0].lift_usd>0
