from scripts.certification.validate_project_state import validate


def test_canonical_project_state_contract():
    messages = validate()
    assert "validated 3 canonical system records" in messages


def test_external_references_have_explicit_method_lanes():
    import json
    from pathlib import Path

    state = json.loads(Path("results/project_state/CANONICAL_STATUS.json").read_text(encoding="utf-8"))
    for record in state["systems"].values():
        assert set(record["accepted_external"]) == {"classical", "quantum_hybrid"}
        assert all(record["accepted_external"][lane]["method"] for lane in ("classical", "quantum_hybrid"))


def test_readme_headline_is_generated_from_canonical_state():
    validate()
