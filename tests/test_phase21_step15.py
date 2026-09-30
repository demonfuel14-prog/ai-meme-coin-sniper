import json
from python.phase21_overnight_research import cycle,load_state
def test_step15(tmp_path):
 h=tmp_path/"h.json";s=tmp_path/"s.json";b=tmp_path/"b.json";h.write_text(json.dumps({"closed_trades":[{"realized_pnl_usd":1} for _ in range(50)]}));cycle(h,s,b);assert load_state(s)["simulation_only"] and b.exists()