import pytest
from python.dashboard_accounting_consistency import normalize_win_rate_percent, reconcile_portfolio_summary

def test_win_rate_normalizer_accepts_ratio_or_percent():
    assert normalize_win_rate_percent(.44)==44.0
    assert normalize_win_rate_percent(44)==44.0
    with pytest.raises(ValueError): normalize_win_rate_percent(4400)

def test_portfolio_reconciliation():
    r=reconcile_portfolio_summary({'starting_balance':1000,'virtual_balance':431.02,'open_position_value':538.39,'portfolio_value':969.41,'total_pnl':-30.59}); assert r['consistent']