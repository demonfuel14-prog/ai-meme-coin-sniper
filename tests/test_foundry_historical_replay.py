from python.foundry_historical_replay import chronological_replay

def test_historical_replay_is_chronological_and_correlated():
    opp=[{'timestamp':'2026-01-02','opportunity_id':'o2'},{'timestamp':'2026-01-01','opportunity_id':'o1'}]
    rows=chronological_replay(opp,['a','b'],lambda s,o:{'action':'WAIT'},lambda s,o,d:None); assert [r.opportunity_id for r in rows[:2]]==['o1','o1'] and len({r.opportunity_id for r in rows})==2
