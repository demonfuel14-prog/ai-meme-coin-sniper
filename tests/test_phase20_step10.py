from python.phase20_safety_review import gate_state


def test_all_live_capability_gates_default_to_false():
    state = gate_state()
    assert state
    assert all(value is False for value in state.values())