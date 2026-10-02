from python.foundry_ablation import analyze_ablations,complexity_adjusted_score

def test_ablation_identifies_non_contributor():
    r=analyze_ablations(2,[{'component':'x','expectancy_usd':2.5}]); assert r[0].keep is False and complexity_adjusted_score(2,10)<2
