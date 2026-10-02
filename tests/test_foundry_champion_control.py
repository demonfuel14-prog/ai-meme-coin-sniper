import pytest
from pathlib import Path
from python.foundry_strategy_store import upsert_strategy
from python.foundry_champion_control import activate_foundry_champion,monitor_champion_decay

def test_manual_foundry_activation_is_protected_and_dashboard_controls_exist(tmp_path):
    s=tmp_path/'store.json'; a=tmp_path/'active.json'; upsert_strategy(s,'q',genome={'x':1},evidence_fingerprint='e',status='QUALIFIED',qualification={'score':2})
    with pytest.raises(PermissionError): activate_foundry_champion(store_path=s,strategy_id='q',activation_path=a,password_ok=False,confirmation='USE THIS STRATEGY')
    m=activate_foundry_champion(store_path=s,strategy_id='q',activation_path=a,password_ok=True,confirmation='USE THIS STRATEGY'); assert m['automatic_switch'] is False and m['production_runtime_connected'] is False
    assert monitor_champion_decay([-1,-1],[2,2])['recommend_replacement_review'] is True
    text=Path('dashboard.py').read_text(encoding='utf-8'); assert 'VIEW COMPLETE STRATEGY' in text and 'COMPARE WITH CURRENT CHAMPION' in text and 'USE THIS STRATEGY' in text and '/api/foundry/activate' in text and '/api/foundry/rollback' in text
