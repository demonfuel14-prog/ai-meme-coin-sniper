from __future__ import annotations

from typing import Any,Iterable,Mapping
VERSION='phase24_foundry_exit_evolution_lab_v1'
SUPPORTED_EXIT_ARCHITECTURES=('fixed_tp_sl','trailing_profit','trailing_stop','hybrid','break_even','partial','dynamic','momentum','liquidity','time')
def compare_exit_outcomes(outcomes:Iterable[Mapping[str,Any]])->list[dict[str,Any]]:
    grouped={}
    for r in outcomes:
        arch=str(r.get('exit_architecture') or ''); oid=str(r.get('opportunity_id') or '')
        if arch not in SUPPORTED_EXIT_ARCHITECTURES or not oid: continue
        grouped.setdefault(arch,{})[oid]=float(r.get('net_pnl_usd') or 0.0)
    all_opps=set().union(*(set(v) for v in grouped.values())) if grouped else set(); result=[]
    for arch,by in grouped.items():
        vals=[by[o] for o in sorted(all_opps) if o in by]; result.append({'exit_architecture':arch,'shared_opportunities':len(vals),'total_net_pnl_usd':sum(vals),'expectancy_usd':sum(vals)/len(vals) if vals else 0.0})
    return sorted(result,key=lambda x:(x['expectancy_usd'],x['total_net_pnl_usd'],x['exit_architecture']),reverse=True)
def exit_lab_manifest(): return {'version':VERSION,'architectures':list(SUPPORTED_EXIT_ARCHITECTURES),'same_opportunity_comparison_required':True,'automatic_production_promotion':False}
