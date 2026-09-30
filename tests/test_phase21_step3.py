from python.phase21_overnight_research import contract
def test_step3():
 c=contract(); assert c["simulation_only"] and not c["production_champion_mutation_allowed"] and not c["automatic_production_promotion_allowed"] and not c["live_execution_allowed"] and not c["holdout_used_for_ranking"]