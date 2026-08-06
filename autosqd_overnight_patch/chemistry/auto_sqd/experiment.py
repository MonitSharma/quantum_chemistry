"""Editable AutoSQD policy surface.

An LLM/code agent may edit only the four functions below.  The evaluator,
Hamiltonian, cached CUDA-Q shot pools, recovery implementation, train/dev
splits, and objective remain fixed.
"""
from __future__ import annotations

import math
from typing import Any


POLICY_NAME = "novelty_ucb_v0"


def choose_candidate(state: dict[str, Any], candidates: list[dict[str, Any]]) -> str:
    """Choose the circuit whose next cached shot chunk should be consumed."""
    untried = [candidate for candidate in candidates if candidate["pulls"] == 0]
    if untried:
        # Cheap deterministic opening: try shallower circuits first.
        return min(
            untried,
            key=lambda candidate: (
                candidate.get("two_qubit_gates", 10**12),
                candidate["candidate_id"],
            ),
        )["candidate_id"]

    total_pulls = max(1, sum(candidate["pulls"] for candidate in candidates))
    best_id = None
    best_score = -float("inf")
    for candidate in candidates:
        pulls = max(1, candidate["pulls"])
        novelty = float(candidate.get("mean_novelty", 0.0))
        validity = float(candidate.get("mean_valid_fraction", 0.0))
        gain_per_1k = float(candidate.get("energy_gain_mha_per_1000_shots", 0.0))
        exploration = math.sqrt(2.0 * math.log(total_pulls + 1.0) / pulls)

        # These quantities are all observable during deployment; no reference
        # energy is exposed to the policy.
        score = (
            0.45 * novelty
            + 0.20 * validity
            + 0.25 * min(max(gain_per_1k / 10.0, 0.0), 1.0)
            + 0.10 * exploration
        )
        if score > best_score:
            best_score = score
            best_id = candidate["candidate_id"]
    if best_id is None:
        raise RuntimeError("No candidate was selected.")
    return best_id


def choose_chunk_size(state: dict[str, Any]) -> int:
    """Choose the next shot increment."""
    remaining = int(state["shot_budget"] - state["total_shots"])
    default_chunk = int(state["default_chunk"])
    return max(0, min(default_chunk, remaining))


def recovery_configuration(state: dict[str, Any]) -> dict[str, Any]:
    """Choose bounded S-CORE settings for this online evaluation."""
    fraction = state["total_shots"] / max(1, state["shot_budget"])
    if fraction < 0.75:
        return {"n_iter": 1, "determinant_cap": 128}
    return {"n_iter": 2, "determinant_cap": 256}


def should_stop(state: dict[str, Any]) -> bool:
    """Reference-free early stopping rule."""
    if state["total_shots"] >= state["shot_budget"]:
        return True
    # Do not stop before every circuit has received one chunk.
    if any(candidate["pulls"] == 0 for candidate in state["candidates"]):
        return False
    return (
        state["stagnant_rounds"] >= 4
        and state["global_recent_novelty"] < 0.02
    )
