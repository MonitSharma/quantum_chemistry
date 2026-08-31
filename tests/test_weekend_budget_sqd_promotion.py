from scripts.weekend_budget_sqd.promotion_gate import next_budget


def test_promotion_boundaries():
    assert next_budget(4.999, 10_000) is None
    assert next_budget(5.0, 10_000) is None
    assert next_budget(9.999, 10_000) is None
    assert next_budget(9.999, 10_000, scientific_question=True) == 50_000
    assert next_budget(10.0, 10_000) == 50_000
    assert next_budget(100.0, 10_000) == 50_000


def test_k50_requires_incremental_evidence_and_question():
    assert next_budget(20.0, 50_000, scientific_question=True) is None
    assert next_budget(20.0, 50_000, scientific_question=True, incremental_improvement_mha=4.999, late_stage_slope_mha=1.0) is None
    assert next_budget(20.0, 50_000, scientific_question=True, incremental_improvement_mha=5.0, late_stage_slope_mha=0.0) is None
    assert next_budget(20.0, 50_000, scientific_question=True, incremental_improvement_mha=5.0, late_stage_slope_mha=0.1) == 200_000
    assert next_budget(100.0, 50_000, scientific_question=True, incremental_improvement_mha=20.0, late_stage_slope_mha=1.0, numerical_issues=True) is None
