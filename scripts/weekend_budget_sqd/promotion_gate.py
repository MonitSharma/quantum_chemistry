"""Conservative bounded determinant-ladder promotion policy.

``improvement_mha`` is improvement versus the matched baseline (positive is
better).  Absolute error is deliberately not an authorization signal: a
large remaining gap cannot by itself justify a larger determinant budget.
"""
from __future__ import annotations


def next_budget(
    improvement_mha: float,
    current_budget: int,
    *,
    scientific_question: bool = False,
    incremental_improvement_mha: float | None = None,
    late_stage_slope_mha: float | None = None,
    numerical_issues: bool = False,
) -> int | None:
    """Return the permitted next budget, or ``None`` when held/stopped.

    At K=10k, 5--10 mHa is a hold and needs an explicit question for one
    follow-up; 10--30 mHa permits K50.  K200 requires evidence from the K10
    to K50 transition, a healthy late-stage slope, no numerical issues, and a
    documented scientific question.  No larger budget is automatic.
    """
    if numerical_issues:
        return None
    if current_budget == 10_000:
        if improvement_mha < 5.0:
            return None
        if improvement_mha < 10.0 and not scientific_question:
            return None
        return 50_000
    if current_budget == 50_000:
        if not scientific_question:
            return None
        if incremental_improvement_mha is None or incremental_improvement_mha < 5.0:
            return None
        if late_stage_slope_mha is None or late_stage_slope_mha <= 0.0:
            return None
        return 200_000
    return None
