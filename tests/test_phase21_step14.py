import json
from python.phase21_overnight_research import cycle
def test_step14(tmp_path):
 h=tmp_path/"h.json";s=tmp_path/"s.json";b=tmp_path/"b.json";h.write_text(json.dumps({"closed_trades":[{"realized_pnl_usd":1} for _ in range(40)]})); assert cycle(h,s,b)["cycle_result"]=="evaluated" and cycle(h,s,b)["cycle_result"]=="no_new_data"