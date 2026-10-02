from python.foundry_counterfactual_learning import build_learning_record,summarize_decision_learning

def test_counterfactual_learning_does_not_inflate_opportunities():
    a=build_learning_record({'strategy_id':'a','opportunity_id':'o1','action':'WAIT'},enter_counterfactual={'net_pnl_usd':5,'mfe_pct':8,'mae_pct':-1})
    b=build_learning_record({'strategy_id':'b','opportunity_id':'o1','action':'REJECT'},enter_counterfactual={'net_pnl_usd':-4})
    s=summarize_decision_learning([a,b]); assert s['records']==2 and s['independent_opportunities']==1 and s['counterfactuals_are_independent_samples'] is False
