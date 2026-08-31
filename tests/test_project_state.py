from scripts.certification.validate_project_state import validate


def test_canonical_project_state_contract():
    messages = validate()
    assert "validated 3 canonical system records" in messages
