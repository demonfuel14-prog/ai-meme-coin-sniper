from python.phase20_safety_review import risk_register


def test_final_risk_register_blocks_every_live_transition_capability():
    risks = risk_register()
    names = {item["risk"] for item in risks}
    assert {"wallet_or_key_material", "transaction_signing", "funding", "live_order_submission", "real_money_execution"}.issubset(names)
    assert all(item["control"] == "not_integrated" for item in risks)
    assert all(item["status"] == "blocked" for item in risks)