from pathlib import Path
from python.foundry_strategy_hq_interface import interface_manifest

def test_strategy_hq_interface_contract_and_dashboard_patch():
    m=interface_manifest(); assert len(m['sections'])==9 and m['visible_old_phase23_strategy_labs'] is False
    text=Path('dashboard.py').read_text(encoding='utf-8'); assert 'Strategy HQ' in text and 'foundryStrategyHQPanel' in text and '/api/foundry/strategy-hq' in text and 'phase23EvolutionPanel" hidden' in text
