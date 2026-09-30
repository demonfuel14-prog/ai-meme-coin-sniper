from pathlib import Path
from python.phase21_overnight_research import contract
def test_step20():
 c=contract(); s=Path("run_bot.py").read_text(); assert c["simulation_only"] and not c["production_champion_mutation_allowed"] and not c["automatic_production_promotion_allowed"] and not c["holdout_used_for_ranking"] and not c["live_execution_allowed"] and '@app.get("/phase21/research")' in s