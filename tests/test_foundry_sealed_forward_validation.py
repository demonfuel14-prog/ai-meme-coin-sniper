import pytest
from python.foundry_sealed_forward_validation import seal_forward_evidence,verify_seal,assert_candidate_not_trained_on_seal

def test_sealed_forward_blocks_training_overlap():
    s=seal_forward_evidence([{'opportunity_id':'o9','x':1}]); assert verify_seal(s)
    with pytest.raises(ValueError): assert_candidate_not_trained_on_seal(['o9'],s)
