from __future__ import annotations
import hashlib,json,math,os,threading,time
from dataclasses import asdict,dataclass
from datetime import datetime,timezone
from pathlib import Path
from typing import Any
from python.storage_paths import data_path
VERSION="phase21_overnight_research_v1"; HISTORY=data_path("paper_trade_history.json"); STATE=data_path("phase21_research_state.json"); BOARD=data_path("phase21_candidate_leaderboard.json")
INTERVAL=max(3600,int(os.getenv("PHASE21_RESEARCH_INTERVAL_SECONDS","3600"))); MIN_VAL=25; MAX_GAP=15.0; _started=False; _lock=threading.Lock()
@dataclass(frozen=True)
class Row: i:int; pnl:float; win:bool; liquidity:float|None=None; score:float|None=None; transactions:float|None=None; ratio:float|None=None
@dataclass(frozen=True)
class Stats: trades:int; wins:int; win_rate:float; wilson_lower_95:float; expectancy:float; profit_factor:float|None; max_drawdown:float
def contract(): return {"simulation_only":True,"production_champion_mutation_allowed":False,"automatic_production_promotion_allowed":False,"live_execution_allowed":False,"holdout_used_for_ranking":False,"interval_seconds":INTERVAL}
def num(v):
 try:
  x=float(v); return x if math.isfinite(x) else None
 except (TypeError,ValueError): return None
def pick(d,*names):
 for n in names:
  if n in d and d[n] is not None:return d[n]
def normalize(raw,i):
 if not isinstance(raw,dict):return None
 pnl=num(pick(raw,"realized_pnl_usd","realized_pnl","pnl_usd","pnl"))
 if pnl is None:return None
 e=raw.get("entry_snapshot") if isinstance(raw.get("entry_snapshot"),dict) else {}
 def v(*n):
  x=pick(raw,*n); return x if x is not None else pick(e,*n)
 b=num(v("buys_at_entry","buys")); s=num(v("sells_at_entry","sells")); r=num(v("buy_sell_ratio_at_entry","buy_sell_ratio"))
 if r is None and b is not None and s and s>0:r=b/s
 return Row(i,pnl,pnl>0,num(v("liquidity_at_entry","liquidity_usd_at_entry","liquidity_usd","liquidity")),num(v("score_at_entry","score")),num(v("transactions_at_entry","transactions")),r)
def load_rows(path=HISTORY):
 if not path.exists():return []
 try:p=json.loads(path.read_text(encoding="utf-8"))
 except (OSError,json.JSONDecodeError):return []
 out=[]
 for i,x in enumerate(p.get("closed_trades",[]) if isinstance(p,dict) else []):
  r=normalize(x,i)
  if r:out.append(r)
 return out
def completeness(rows):
 if not rows:return {x:0.0 for x in ("liquidity","score","transactions","ratio")}
 return {x:round(100*sum(getattr(r,x) is not None for r in rows)/len(rows),2) for x in ("liquidity","score","transactions","ratio")}
def split(rows):
 a=int(len(rows)*.6); b=int(len(rows)*.8); return rows[:a],rows[a:b],rows[b:]
def wilson(w,n,z=1.959963984540054):
 if not n:return 0.0
 p=w/n; d=1+z*z/n; return max(0,(p+z*z/(2*n)-z*math.sqrt((p*(1-p)+z*z/(4*n))/n))/d)*100
def stats(rows):
 if not rows:return Stats(0,0,0,0,0,None,0)
 wins=sum(r.win for r in rows); pnl=[r.pnl for r in rows]; gp=sum(x for x in pnl if x>0); gl=abs(sum(x for x in pnl if x<0)); eq=peak=dd=0
 for x in pnl:eq+=x; peak=max(peak,eq); dd=max(dd,peak-eq)
 return Stats(len(rows),wins,100*wins/len(rows),wilson(wins,len(rows)),sum(pnl)/len(rows),None if gl==0 else gp/gl,dd)
def qs(vals):
 vals=sorted(set(vals));
 if len(vals)<4:return vals
 return sorted(set(vals[int((len(vals)-1)*q)] for q in (.25,.5,.75)))
def candidates(dev):
 out=[{"name":"baseline","filters":{}}]
 for f in ("liquidity","score","transactions","ratio"):
  vals=[float(getattr(r,f)) for r in dev if getattr(r,f) is not None]
  for q in qs(vals):out.append({"name":f"{f}>={q:g}","filters":{f:q}})
 return out
def apply(rows,c): return [r for r in rows if all(getattr(r,f) is not None and getattr(r,f)>=v for f,v in c.get("filters",{}).items())]
def evidence(c,dev,val):
 ds=stats(apply(dev,c)); vs=stats(apply(val,c)); gap=abs(ds.win_rate-vs.win_rate); ok=vs.trades>=MIN_VAL and vs.expectancy>0 and (vs.profit_factor is None or vs.profit_factor>1) and gap<=MAX_GAP
 return {"name":c["name"],"filters":c["filters"],"development":asdict(ds),"validation":asdict(vs),"generalization_gap_pct":gap,"eligible":ok,"rank":[vs.wilson_lower_95,vs.expectancy,-vs.max_drawdown]}
def fingerprint(rows): return hashlib.sha256(json.dumps([(r.i,round(r.pnl,8)) for r in rows],separators=(",",":")).encode()).hexdigest()
def atomic(path,payload):
 path.parent.mkdir(parents=True,exist_ok=True); t=path.with_suffix(path.suffix+".tmp"); t.write_text(json.dumps(payload,indent=2,sort_keys=True),encoding="utf-8"); os.replace(t,path)
def load_state(path=STATE):
 try:return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
 except (OSError,json.JSONDecodeError):return {}
def cycle(history=HISTORY,state=STATE,board=BOARD):
 rows=load_rows(history); fp=fingerprint(rows); old=load_state(state)
 if old.get("dataset_fingerprint")==fp:return {**old,"cycle_result":"no_new_data"}
 dev,val,hold=split(rows); ev=[evidence(c,dev,val) for c in candidates(dev)]; ev.sort(key=lambda x:tuple(x["rank"]),reverse=True); eligible=[x for x in ev if x["eligible"]]; champ=eligible[0] if eligible else None; now=datetime.now(timezone.utc).isoformat()
 s={"version":VERSION,"updated_at":now,"cycle_count":int(old.get("cycle_count",1 if old.get("updated_at") else 0))+1,"cycle_result":"evaluated","dataset_fingerprint":fp,"total_rows":len(rows),"development_rows":len(dev),"validation_rows":len(val),"sealed_holdout_rows":len(hold),"feature_completeness":completeness(rows),"baseline_validation":asdict(stats(val)),"research_champion":champ,"candidates_evaluated":len(ev),"eligible_candidates":len(eligible),"simulation_only":True,"production_champion_changed":False,"automatic_production_promotion_allowed":False,"holdout_used_for_ranking":False}
 atomic(state,s); atomic(board,{"updated_at":now,"dataset_fingerprint":fp,"candidates":ev[:25],"holdout_used_for_ranking":False}); return s
def status():
 s=load_state(); ch=s.get("research_champion") or {}; v=ch.get("validation") or {}; d=ch.get("development") or {}; baseline=s.get("baseline_validation") or {}; c=contract(); rows=load_rows(); paper=asdict(stats(rows)); board=load_state(BOARD)
 def delta(a,b):
  return None if a is None or b is None else float(a)-float(b)
 vr=v.get("win_rate"); bwr=baseline.get("win_rate"); pwr=paper.get("win_rate"); improvement=delta(vr,bwr); paper_improvement=delta(vr,pwr); relative=None if improvement is None or not bwr else improvement/float(bwr)*100.0; target_gap=None if vr is None else max(0.0,50.0-float(vr))
 top=[]
 for item in (board.get("candidates",[]) if isinstance(board,dict) else [])[:5]:
  iv=item.get("validation") or {}
  top.append({"name":item.get("name"),"eligible":item.get("eligible",False),"validation_trades":iv.get("trades",0),"validation_win_rate":iv.get("win_rate"),"wilson_lower_95":iv.get("wilson_lower_95"),"expectancy":iv.get("expectancy"),"profit_factor":iv.get("profit_factor"),"generalization_gap_pct":item.get("generalization_gap_pct")})
 return {"ready":True,"simulation_only":True,"research_only":True,"interval_seconds":INTERVAL,"last_cycle":s.get("updated_at"),"cycle_result":s.get("cycle_result","not_run"),"cycle_count":s.get("cycle_count",1 if s.get("updated_at") else 0),"total_rows":s.get("total_rows",0),"development_rows":s.get("development_rows",0),"validation_rows":s.get("validation_rows",0),"sealed_holdout_rows":s.get("sealed_holdout_rows",0),"candidates_evaluated":s.get("candidates_evaluated",0),"eligible_candidates":s.get("eligible_candidates",0),"feature_completeness":s.get("feature_completeness",{}),"paper_closed_trades":paper.get("trades",0),"paper_win_rate":pwr,"paper_expectancy":paper.get("expectancy"),"paper_profit_factor":paper.get("profit_factor"),"paper_max_drawdown":paper.get("max_drawdown"),"baseline_validation_trades":baseline.get("trades",0),"baseline_validation_win_rate":bwr,"baseline_wilson_lower_95":baseline.get("wilson_lower_95"),"baseline_expectancy":baseline.get("expectancy"),"baseline_profit_factor":baseline.get("profit_factor"),"baseline_max_drawdown":baseline.get("max_drawdown"),"research_champion":ch.get("name"),"research_filters":ch.get("filters",{}),"research_development_win_rate":d.get("win_rate"),"research_validation_trades":v.get("trades",0),"validation_win_rate":vr,"wilson_lower_95":v.get("wilson_lower_95"),"expectancy":v.get("expectancy"),"profit_factor":v.get("profit_factor"),"max_drawdown":v.get("max_drawdown"),"generalization_gap_pct":ch.get("generalization_gap_pct"),"win_rate_improvement_pct_points":improvement,"relative_win_rate_improvement_pct":relative,"improvement_vs_paper_pct_points":paper_improvement,"target_win_rate_pct":50.0,"target_gap_pct_points":target_gap,"observed_target_reached":bool(vr is not None and float(vr)>=50.0),"confidence_target_reached":bool(v.get("wilson_lower_95") is not None and float(v.get("wilson_lower_95"))>=50.0),"top_candidates":top,**{k:c[k] for k in ("production_champion_mutation_allowed","automatic_production_promotion_allowed","holdout_used_for_ranking","live_execution_allowed")}}
def _worker():
 while True:
  try:cycle()
  except Exception:pass
  time.sleep(INTERVAL)
def start_worker():
 global _started
 with _lock:
  if _started:return False
  threading.Thread(target=_worker,name="phase21-research",daemon=True).start(); _started=True; return True