from scripts.weekend_budget_sqd.promotion_gate import next_budget


def test_promotion_boundaries():
    assert next_budget(4.999, 10_000) is None
    assert next_budget(5.0, 10_000) == 50_000
    assert next_budget(20.0, 10_000) == 50_000
    assert next_budget(20.001, 10_000) == 50_000
    assert next_budget(20.0, 50_000) is None
    assert next_budget(20.001, 50_000) == 200_000
