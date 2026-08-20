"""Portable Stage-A research utilities for the 2Fe-2S pre-server milestone.

These helpers are deliberately provider-free: they describe candidates,
compare determinant seed sets, and record classical-preselection novelty.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
from typing import Iterable, Mapping, Sequence

from .determinants import Determinant


def _hash(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


@dataclass(frozen=True)
class CorrelatedCandidateSpec:
    candidate_id: str
    system: str
    orbital_basis: str
    reference_determinant: tuple[int, int]
    generator_type: str
    generator_orbitals: tuple[tuple[int, int], ...]
    spin_labels: tuple[tuple[int, int], ...]
    generator_ordering: tuple[int, ...]
    angle: tuple[float, ...]
    layer: tuple[int, ...]
    source_ranking_rule: str
    source_reference_hash: str
    random_seed: int
    split_provenance: str = "not_applicable"

    def manifest(self) -> dict:
        result = asdict(self)
        result["reference_determinant"] = list(self.reference_determinant)
        result["generator_orbitals"] = [list(x) for x in self.generator_orbitals]
        result["spin_labels"] = [list(x) for x in self.spin_labels]
        result["generator_ordering"] = list(self.generator_ordering)
        result["angle"] = [float(x) for x in self.angle]
        result["layer"] = list(self.layer)
        result["candidate_hash"] = _hash(result)
        return result


def compress_generators(spec: CorrelatedCandidateSpec, sizes: Sequence[int], scores: Sequence[float]) -> list[CorrelatedCandidateSpec]:
    """Keep the highest-scoring generators with stable index tie-breaking."""
    if len(scores) != len(spec.generator_orbitals):
        raise ValueError("scores must match generator count")
    order = sorted(range(len(scores)), key=lambda i: (-float(scores[i]), i))
    out = []
    for size in sizes:
        if size <= 0 or size > len(order):
            raise ValueError(f"invalid generator size {size}")
        keep = sorted(order[:size])
        out.append(CorrelatedCandidateSpec(
            candidate_id=f"{spec.candidate_id}_G{size}", system=spec.system,
            orbital_basis=spec.orbital_basis, reference_determinant=spec.reference_determinant,
            generator_type=spec.generator_type, generator_orbitals=tuple(spec.generator_orbitals[i] for i in keep),
            spin_labels=tuple(spec.spin_labels[i] for i in keep), generator_ordering=tuple(range(size)),
            angle=tuple(spec.angle[i] for i in keep), layer=tuple(spec.layer[i] for i in keep),
            source_ranking_rule=spec.source_ranking_rule, source_reference_hash=spec.source_reference_hash,
            random_seed=spec.random_seed, split_provenance=spec.split_provenance))
    return out


def novelty_metrics(samples: Iterable[Determinant], cheap: Iterable[Determinant], *, hf: Determinant | None = None) -> dict:
    support = set(samples)
    cheap_set = set(cheap)
    novel = support - cheap_set
    def rank_ge_two(items):
        return sum(d.excitation_rank(hf) >= 2 for d in items) if hf is not None else None
    mixed = lambda items: sum(d.alpha != 0 and d.beta != 0 for d in items)
    return {"unique_support": len(support), "classical_overlap_support": len(support & cheap_set),
            "novel_support": len(novel), "novel_mixed_spin_support": mixed(novel),
            "novel_rank_ge_2_support": rank_ge_two(novel), "cheap_policy_size": len(cheap_set)}


def matched_seed_manifest(arms: Mapping[str, Iterable[Determinant]], *, anchor_count: int, method: str, coefficient_core: int, batch_size: int, target_size: int) -> dict:
    """Create a common-settings, hash-linked seed comparison manifest."""
    rows = []
    for name in sorted(arms):
        dets = list(dict.fromkeys(arms[name]))
        rows.append({"arm": name, "support": len(dets), "ordered_hash": _hash([(d.alpha, d.beta) for d in dets])})
    return {"schema_version": 1, "settings": {"anchor_count": anchor_count, "method": method, "coefficient_core": coefficient_core, "batch_size": batch_size, "target_size": target_size}, "arms": rows, "provider_calls": 0, "emulator_hqc": 0, "physical_hqc": 0}


def lucj_three_rotation_audit() -> dict:
    """Return a fail-closed audit for ordered overlapping inverse rotations.

    The current public sampler stores one layer as a forward edge list and
    negates angles without reversing that list.  For three overlapping gates
    this is not the inverse product, so the implementation is quarantined.
    """
    edges = [(0, 1), (1, 2), (2, 3)]
    return {"status": "LUCJ_IMPLEMENTATION_UNRESOLVED", "reason": "inverse product requires reversed edge order", "witness_edges": edges, "custom_sampler_allowed": False}
