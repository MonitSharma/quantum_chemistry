"""Fixed-budget Ext-SQD-style recovery from an ordered determinant proposal.

The recovery is intentionally explicit about what is and is not classical:
the supplied proposal order is frozen before solving, no physical output is
used to tune it, and every intermediate space is an exact joint variational
subspace.  This is a lightweight recovery layer, not a claim to reproduce a
particular vendor's proprietary Ext-SQD implementation.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from .determinants import Determinant, hash_determinant_set
from .fixed_subspace_solver import solve_exact_joint_subspace


@dataclass(frozen=True)
class RecoveryStep:
    iteration: int
    status: str
    added: int
    basis_size: int
    energy_Eh: float | None
    residual_norm: float | None
    basis_hash: str


def recover_ext_sqd(
    anchor_ordering: Sequence[Determinant],
    proposal_ordering: Sequence[Determinant],
    h1e,
    eri,
    ecore: float,
    nelec: tuple[int, int],
    *,
    target_size: int,
    batch_size: int,
    max_iterations: int,
    tolerance: float = 1e-8,
) -> dict:
    """Recover a fixed-size variational space from a frozen proposal stream."""
    if target_size <= 0 or batch_size <= 0 or max_iterations <= 0:
        raise ValueError("target_size, batch_size, and max_iterations must be positive")
    basis: list[Determinant] = []
    seen: set[Determinant] = set()
    for determinant in anchor_ordering:
        if determinant not in seen:
            basis.append(determinant)
            seen.add(determinant)
        if len(basis) >= min(target_size, len(anchor_ordering)):
            break
    if not basis:
        raise ValueError("anchor ordering cannot be empty")

    proposal = [d for d in proposal_ordering if d not in seen]
    steps: list[RecoveryStep] = []
    for iteration in range(1, max_iterations + 1):
        if len(basis) >= target_size:
            break
        additions = proposal[: min(batch_size, target_size - len(basis))]
        proposal = proposal[len(additions):]
        if not additions:
            steps.append(RecoveryStep(iteration, "support_shortfall", 0, len(basis), None, None, hash_determinant_set(basis)))
            break
        basis.extend(additions)
        result = solve_exact_joint_subspace(basis, h1e, eri, ecore, nelec, tolerance=tolerance)
        steps.append(RecoveryStep(
            iteration,
            "ok" if result.converged else "solver_residual_above_tolerance",
            len(additions),
            len(basis),
            float(result.variational_energy),
            None if result.residual_norm is None else float(result.residual_norm),
            hash_determinant_set(basis),
        ))
    terminal = steps[-1] if steps else None
    return {
        "schema_version": 1,
        "status": "RECOVERED" if len(basis) >= target_size else "SUPPORT_SHORTFALL",
        "target_size": int(target_size),
        "batch_size": int(batch_size),
        "max_iterations": int(max_iterations),
        "returned_basis_size": len(basis),
        "basis_hash": hash_determinant_set(basis),
        "proposal_ordering_policy": "frozen caller-provided order; no post-measurement Hamiltonian reranking",
        "steps": [step.__dict__ for step in steps],
        "terminal_energy_Eh": None if terminal is None else terminal.energy_Eh,
        "terminal_residual_norm": None if terminal is None else terminal.residual_norm,
    }
