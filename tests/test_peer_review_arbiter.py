import pytest
import json

def test_initial_state(direct_deploy):
    # Deploy contract and check initial count is 0
    contract = direct_deploy("contracts/peer_review_arbiter.py", sdk_version="v0.2.16")
    assert contract.get_total_records() == 0

def test_input_validation(direct_deploy, direct_vm):
    contract = direct_deploy("contracts/peer_review_arbiter.py", sdk_version="v0.2.16")
    
    # Test empty original_work
    with pytest.raises(Exception) as excinfo:
        contract.evaluate_peer_review("", "Student peer review")
    assert "original_work must not be empty" in str(excinfo.value)
    
    # Test empty peer_review_text
    with pytest.raises(Exception) as excinfo:
        contract.evaluate_peer_review("Math fraction solution", "")
    assert "peer_review_text must not be empty" in str(excinfo.value)

def test_evaluate_peer_review_happy_path(direct_deploy, direct_vm):
    contract = direct_deploy("contracts/peer_review_arbiter.py", sdk_version="v0.2.16")
    
    # Mock LLM verdict
    direct_vm.mock_llm(
        r".*",
        '{"quality_tier": "CONSTRUCTIVE", "confidence": 95, "feedback_for_reviewer": "Great job! Your review was polite, helpful, and highlighted correct simplification steps."}'
    )
    
    # Execute evaluation
    contract.evaluate_peer_review(
        original_work="Math solution: 3/4 x 2/5 = 6/20 = 3/10",
        peer_review_text="You did a great job! The simplified fraction is correct, but write the numbers a bit larger next time so it is easier to read."
    )
    
    assert contract.get_total_records() == 1
    
    # Retrieve and parse record
    record_json = contract.get_record("0")
    record = json.loads(record_json)
    
    assert record["id"] == "0"
    assert record["original_work"] == "Math solution: 3/4 x 2/5 = 6/20 = 3/10"
    assert record["peer_review_text"] == "You did a great job! The simplified fraction is correct, but write the numbers a bit larger next time so it is easier to read."
    assert record["quality_tier"] == "CONSTRUCTIVE"
    assert record["confidence"] == 95
    assert record["feedback_for_reviewer"] == "Great job! Your review was polite, helpful, and highlighted correct simplification steps."
