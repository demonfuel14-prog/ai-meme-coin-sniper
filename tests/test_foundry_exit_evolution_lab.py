from python.foundry_exit_evolution_lab import compare_exit_outcomes,exit_lab_manifest

def test_exit_lab_uses_same_opportunity_identity():
    r=compare_exit_outcomes([{'exit_architecture':'fixed_tp_sl','opportunity_id':'o1','net_pnl_usd':1},{'exit_architecture':'trailing_stop','opportunity_id':'o1','net_pnl_usd':2}]); assert len(r)==2 and all(x['shared_opportunities']==1 for x in r); assert exit_lab_manifest()['same_opportunity_comparison_required']
