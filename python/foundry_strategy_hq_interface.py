from __future__ import annotations

VERSION='phase24_foundry_strategy_hq_interface_v1'
STRATEGY_HQ_SECTIONS=('Foundry Command Center','Research Labs','Top Discoveries','Champion vs Candidates','Exit Intelligence Lab','Market & Coin Intelligence','Strategy Store','Research Evidence','System Health')
VISIBLE_PHASE23_STRATEGY_LABS=False
PHASE23_HISTORICAL_EVIDENCE_PRESERVED=True
def interface_manifest(): return {'version':VERSION,'sections':list(STRATEGY_HQ_SECTIONS),'visible_old_phase23_strategy_labs':VISIBLE_PHASE23_STRATEGY_LABS,'phase23_historical_evidence_preserved':PHASE23_HISTORICAL_EVIDENCE_PRESERVED}
