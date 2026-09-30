from python.phase20_safety_review import evaluate_live_gate, gate_state


def test_any_enabled_live_capability_blocks_safety_gate():
    safe = evaluate_live_gate(gate_state())
    assert safe["safe"] is True
    assert safe["live_transition_authorized"] is False
    unsafe = evaluate_live_gate(gate_state({"live_order_submission": True}))
    assert unsafe["blocked"] is True
    assert unsafe["enabled_capabilities"] == ("live_order_submission",)
    assert unsafe["live_transition_authorized"] is False