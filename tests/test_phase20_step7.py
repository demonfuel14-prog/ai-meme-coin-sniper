from python.phase20_safety_review import find_sensitive_fields


def test_sensitive_persistent_fields_are_detected_without_values():
    state = {"safe": 1, "nested": {"private_key": "do-not-return", "items": [{"mnemonic": "hidden"}]}}
    found = find_sensitive_fields(state)
    assert "$.nested.private_key" in found
    assert "$.nested.items[0].mnemonic" in found
    assert all("do-not-return" not in item and "hidden" not in item for item in found)