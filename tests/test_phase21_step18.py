from python.phase21_overnight_research import status
def test_step18():
 s=status(); assert s["simulation_only"] and not s["production_champion_mutation_allowed"] and not s["holdout_used_for_ranking"]