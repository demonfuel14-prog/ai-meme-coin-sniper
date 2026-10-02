from __future__ import annotations

from dataclasses import dataclass,asdict
VERSION='phase24_foundry_position_sizing_evolution_v1'
@dataclass(frozen=True)
class SizingDecision:
    requested_usd:float; approved_usd:float; liquidity_utilization_pct:float; exposure_utilization_pct:float; reasons:tuple[str,...]
    def to_dict(self): return asdict(self)
def evolve_position_size(*,base_usd:float,setup_quality:float,liquidity_usd:float,risk_score:float,regime_multiplier:float=1.0,max_liquidity_utilization_pct:float=1.0,max_position_usd:float=500.0,current_exposure_usd:float=0.0,max_total_exposure_usd:float=1500.0)->SizingDecision:
    if base_usd<0 or liquidity_usd<0: raise ValueError('sizes must be non-negative')
    quality=max(0.0,min(1.0,float(setup_quality))); risk=max(0.0,min(1.0,float(risk_score)))
    requested=base_usd*(0.5+quality)*(1.0-0.5*risk)*max(0.0,regime_multiplier)
    liq_cap=liquidity_usd*max_liquidity_utilization_pct/100.0; exposure_cap=max(0.0,max_total_exposure_usd-current_exposure_usd)
    approved=max(0.0,min(requested,max_position_usd,liq_cap,exposure_cap)); reasons=[]
    if approved<requested: reasons.append('capped')
    return SizingDecision(requested,approved,0.0 if liquidity_usd<=0 else approved/liquidity_usd*100.0,0.0 if max_total_exposure_usd<=0 else (current_exposure_usd+approved)/max_total_exposure_usd*100.0,tuple(reasons))
