"""Exact-joint augmentation benchmark with frozen duplicate and fallback policy."""
from __future__ import annotations
from .determinants import Determinant
from .fixed_subspace_solver import solve_exact_joint_subspace

def augment(anchor: list[Determinant], candidates: list[Determinant], r: int,
            fallback: list[Determinant] | None = None) -> list[Determinant]:
    """Return exactly r novel candidates, preserving candidate order then fallback order."""
    out, seen = [], set(anchor)
    for d in list(candidates) + list(fallback or []):
        if d not in seen:
            out.append(d); seen.add(d)
            if len(out) == r: return out
    raise ValueError(f"candidate shortfall: requested {r} novel determinants, got {len(out)}")

def evaluate_augmentation(anchor, quantum, classical, r, h1e, eri, ecore, nelec):
    base = solve_exact_joint_subspace(anchor, h1e, eri, ecore, nelec)
    qadd = augment(anchor, quantum, r)
    cadd = augment(anchor, classical, r)
    q = solve_exact_joint_subspace(anchor + qadd, h1e, eri, ecore, nelec)
    c = solve_exact_joint_subspace(anchor + cadd, h1e, eri, ecore, nelec)
    return {"anchor_size": len(anchor), "r": r, "quantum_energy": q.variational_energy,
            "classical_energy": c.variational_energy, "anchor_energy": base.variational_energy,
            "quantum_gain": base.variational_energy - q.variational_energy,
            "classical_gain": base.variational_energy - c.variational_energy,
            "quantum_novel": len(qadd), "classical_novel": len(cadd)}
