"""Bounded determinant-ladder promotion policy."""
from __future__ import annotations


def next_budget(error_mha: float, current_budget: int) -> int | None:
    """Return the only permitted next budget, or None when archived."""
    if error_mha < 5.0:
        return None
    if current_budget == 10_000 and error_mha <= 20.0:
        return 50_000
    if current_budget == 10_000 and error_mha > 20.0:
        return 50_000
    if current_budget == 50_000 and error_mha <= 20.0:
        return None
    if current_budget == 50_000 and error_mha > 20.0:
        return 200_000
    if current_budget == 200_000 and error_mha > 20.0:
        return 1_000_000
    return None
