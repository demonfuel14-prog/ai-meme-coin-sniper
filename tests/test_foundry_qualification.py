from python.foundry_qualification import qualify_strategy

def test_qualification_requires_all_robustness_gates():
    e={'expectancy_usd':2,'profit_factor':1.5,'max_drawdown_pct':10,'consistency_score':.8,'independent_opportunities':50,'walk_forward_pass_rate':.8,'sealed_forward_pass':True,'stress_pass_rate':1,'parameter_robustness':.8}; assert qualify_strategy('s',e).qualified
    e['sealed_forward_pass']=False; assert not qualify_strategy('s',e).qualified
