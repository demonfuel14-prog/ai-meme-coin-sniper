from python.phase20_safety_review import PROHIBITED_CAPABILITIES, phase20_contract


def test_prohibited_live_capabilities_are_explicit_and_denied():
    required = {
        "wallet_integration",
        "private_key_handling",
        "seed_phrase_handling",
        "transaction_signing",
        "funding",
        "exchange_credentials",
        "live_order_submission",
        "real_money_execution",
    }
    assert required.issubset(set(PROHIBITED_CAPABILITIES))
    contract = phase20_contract()
    assert contract["live_transition_authorized"] is False