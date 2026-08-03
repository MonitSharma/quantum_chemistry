"""Exact-joint augmentation with explicit strict and diagnostic modes.

The strict path is the primary scientific path: it never pads a quantum or
classical shortfall.  The diagnostic path may use a declared fallback, but its
rows are structurally distinct and cannot be mistaken for primary evidence.
"""
from __future__ import annotations
from dataclasses import dataclass
from .determinants import Determinant
from .fixed_subspace_solver import solve_exact_joint_subspace

@dataclass(frozen=True)
class AdditionSelection:
    """A provenance-bearing selection result for one augmentation side."""

    status: str
    selected: tuple[Determinant, ...]
    available_novel: int
    requested_r: int
    fallback_used: bool
    proposal_source: str

    @property
    def returned_r(self) -> int:
        return len(self.selected)


def select_novel(anchor: list[Determinant], candidates: list[Determinant], r: int,
                 *, proposal_source: str, mode: str = "strict",
                 fallback: list[Determinant] | None = None) -> AdditionSelection:
    """Select additions without silently padding primary results.

    ``mode='strict'`` returns ``support_shortfall`` when fewer than ``r`` novel
    candidates are available.  ``mode='diagnostic_with_fallback'`` is the only
    mode that may consume the separately supplied fallback list.
    """
    if r < 0:
        raise ValueError("r must be non-negative")
    if mode not in {"strict", "diagnostic_with_fallback"}:
        raise ValueError("mode must be strict or diagnostic_with_fallback")
    anchor_set = set(anchor)
    novel = []
    seen = set(anchor_set)
    for d in candidates:
        if d not in seen:
            novel.append(d); seen.add(d)
    selected = novel[:r]
    if len(selected) == r:
        return AdditionSelection("ok", tuple(selected), len(novel), r, False, proposal_source)
    if mode == "strict":
        return AdditionSelection("support_shortfall", tuple(selected), len(novel), r, False, proposal_source)
    if fallback is None:
        raise ValueError("diagnostic_with_fallback requires an explicit fallback list")
    used_fallback = False
    for d in fallback:
        if d not in seen:
            selected.append(d); seen.add(d); used_fallback = True
            if len(selected) == r:
                return AdditionSelection("diagnostic_with_fallback", tuple(selected), len(novel), r, used_fallback, proposal_source)
    return AdditionSelection("support_shortfall", tuple(selected), len(novel), r, used_fallback, proposal_source)


def augment(anchor: list[Determinant], candidates: list[Determinant], r: int,
            fallback: list[Determinant] | None = None,
            *, mode: str = "strict") -> list[Determinant]:
    """Compatibility wrapper returning exactly ``r`` or raising on shortfall.

    Existing callers that need the old fallback behavior must opt into the
    explicit ``diagnostic_with_fallback`` mode.
    """
    selection = select_novel(anchor, candidates, r, proposal_source="compatibility",
                             mode=mode, fallback=fallback)
    if selection.status == "support_shortfall":
        raise ValueError(f"candidate shortfall: requested {r} novel determinants, got {selection.available_novel}")
    return list(selection.selected)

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


def evaluate_strict_augmentation(anchor: list[Determinant], candidates: list[Determinant],
                                 r: int, h1e, eri, ecore, nelec, *,
                                 proposal_source: str, anchor_method: str = "unknown",
                                 anchor_hash: str = "") -> dict:
    """Evaluate a primary no-fallback row or return an explicit shortfall row."""
    selection = select_novel(anchor, candidates, r, proposal_source=proposal_source, mode="strict")
    row = {"status": selection.status, "anchor_method": anchor_method,
           "anchor_hash": anchor_hash, "anchor_size": len(anchor),
           "proposal_source": proposal_source, "requested_r": r,
           "returned_r": selection.returned_r, "available_novel": selection.available_novel,
           "fallback_used": False, "final_set_hash": None, "solver_residual": None,
           "exact_joint_energy": None, "marginal_gain": None}
    if selection.status != "ok":
        return row
    base = solve_exact_joint_subspace(anchor, h1e, eri, ecore, nelec)
    final = solve_exact_joint_subspace(anchor + list(selection.selected), h1e, eri, ecore, nelec)
    from .determinants import hash_determinant_set
    row.update({"final_set_hash": hash_determinant_set(anchor + list(selection.selected)),
                "solver_residual": final.residual_norm,
                "exact_joint_energy": final.variational_energy,
                "anchor_energy": base.variational_energy,
                "marginal_gain": base.variational_energy - final.variational_energy,
                "final_cardinality": len(anchor) + selection.returned_r})
    return row
