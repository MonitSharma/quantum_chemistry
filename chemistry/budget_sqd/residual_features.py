"""Leakage-resistant aggregation of external selected-space residuals.

The privileged residual evaluator returns determinant-level couplings. This
module is the sole intended compression boundary before proposal generation.
Only aggregate spin occupation moments and excitation-class weights survive.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import time
from typing import Any, Mapping, Sequence

import numpy as np

from .determinants import Determinant, hash_determinant_set
from .external_residual import ExternalResidualResult
from .dynamic_sci import connected_determinants

FEATURE_SCHEMA_VERSION = "residual-features-v1"
_FORBIDDEN_KEYS = {
    "candidate_determinants", "candidate_couplings", "determinants",
    "alpha_determinants", "beta_determinants", "determinant_ids",
    "residual_amplitudes", "couplings", "residual_rankings", "rankings",
    "full_cas_amplitudes", "ci_coefficients", "bitstrings",
}
_FORBIDDEN_KEY_FRAGMENTS = (
    "candidate", "determinant", "bitstring", "coupling", "amplitude",
    "ranking", "wavefunction", "ci_vector",
)


@dataclass(frozen=True)
class ResidualFeatureArtifact:
    schema_version: str
    hamiltonian_hash: str | None
    core_hash: str
    norb: int
    nelec: tuple[int, int]
    external_residual_norm: float
    alpha_marginals: tuple[float, ...]
    beta_marginals: tuple[float, ...]
    alpha_pair_moments: tuple[tuple[float, ...], ...]
    beta_pair_moments: tuple[tuple[float, ...], ...]
    excitation_class_weights: tuple[tuple[str, float], ...]
    feature_definition: tuple[tuple[str, str], ...]
    feature_hash: str

    def to_dict(self) -> dict[str, Any]:
        """Return a safe JSON-compatible payload including its content hash."""
        payload = asdict(self)
        validate_public_feature_payload(payload)
        return payload

    def to_json(self, *, indent: int | None = 2) -> str:
        return json.dumps(self.to_dict(), sort_keys=True, indent=indent, allow_nan=False)


def validate_public_feature_payload(payload: Mapping[str, Any]) -> None:
    """Fail closed if privileged determinant-level data appears in an artifact."""
    def walk(value: Any, where: str = "root") -> None:
        if isinstance(value, Mapping):
            for key, child in value.items():
                lowered = str(key).lower()
                if (lowered in _FORBIDDEN_KEYS or
                        any(fragment in lowered for fragment in _FORBIDDEN_KEY_FRAGMENTS)):
                    raise ValueError(f"privileged residual field is forbidden: {where}.{key}")
                walk(child, f"{where}.{key}")
        elif isinstance(value, (list, tuple)):
            for index, child in enumerate(value):
                walk(child, f"{where}[{index}]")
    walk(payload)


def _excitation_class(det: Determinant, core: Sequence[Determinant]) -> str:
    """Classify by nearest core parent; connected residuals have rank <= 2."""
    best: tuple[int, int, int] | None = None
    for parent in core:
        da = (det.alpha ^ parent.alpha).bit_count() // 2
        db = (det.beta ^ parent.beta).bit_count() // 2
        rank = da + db
        candidate = (rank, da, db)
        if best is None or candidate < best:
            best = candidate
    if best is None:
        raise ValueError("core cannot be empty")
    rank, da, db = best
    if rank == 1 and da == 1:
        return "alpha_single"
    if rank == 1 and db == 1:
        return "beta_single"
    if rank == 2 and da == 2:
        return "alpha_alpha_double"
    if rank == 2 and db == 2:
        return "beta_beta_double"
    if rank == 2 and da == 1 and db == 1:
        return "alpha_beta_double"
    return "other_connected"

def _class_name(rank: int, da: int, db: int) -> str:
    if rank==1: return "alpha_single" if da else "beta_single"
    return "alpha_alpha_double" if da==2 else "beta_beta_double" if db==2 else "alpha_beta_double"

def _indexed_excitation_classes(candidates: Sequence[Determinant], core: Sequence[Determinant], norb: int):
    """Build nearest-parent classes by traversing connected targets once per core parent.

    External residual candidates are all connected to at least one core parent.
    Updating their best ``(rank, da, db)`` key reproduces the legacy all-core
    minimum exactly, while replacing O(n_candidates*n_core) comparisons with
    O(sum connected determinants from core) dictionary lookups.
    """
    index={det:i for i,det in enumerate(candidates)}
    best=[None]*len(candidates)
    for parent in core:
        for target in connected_determinants(parent,norb):
            k=index.get(target)
            if k is None: continue
            da=(target.alpha^parent.alpha).bit_count()//2
            db=(target.beta^parent.beta).bit_count()//2
            key=(da+db,da,db)
            if best[k] is None or key<best[k]: best[k]=key
    return [_class_name(*key) if key is not None else _excitation_class(det,core)
            for det,key in zip(candidates,best)]


def compress_external_residual(
    result: ExternalResidualResult,
    core: Sequence[Determinant],
    *,
    norb: int,
    nelec: tuple[int, int],
    hamiltonian_hash: str | None = None,
    _timings: dict[str, float] | None = None,
) -> ResidualFeatureArtifact:
    """Compress determinant-level external residuals into aggregate moments.

    The returned artifact contains no determinant identifiers or individual
    residual values. Zero residual norm maps to all-zero normalized moments.
    """
    core = tuple(core)
    if not core:
        raise ValueError("core cannot be empty")
    if len(result.candidate_determinants) != len(result.candidate_couplings):
        raise ValueError("candidate determinant/coupling lengths differ")
    if not np.isfinite(result.external_residual_norm) or result.external_residual_norm < 0:
        raise ValueError("external residual norm must be finite and non-negative")
    for det in core:
        det.validate(norb, nelec)
    for det in result.candidate_determinants:
        det.validate(norb, nelec)
    couplings = np.asarray(result.candidate_couplings, dtype=np.float64)
    if not np.all(np.isfinite(couplings)):
        raise ValueError("residual couplings must be finite")
    if result.external_candidate_count != len(result.candidate_determinants):
        raise ValueError("external candidate count does not match candidate data")
    if not np.isclose(np.linalg.norm(couplings), result.external_residual_norm,
                      atol=1e-12, rtol=1e-10):
        raise ValueError("external residual norm does not match determinant couplings")
    weights = np.square(couplings)
    total = float(weights.sum())
    if total > 0.0:
        weights /= total
    alpha = np.zeros(norb, dtype=np.float64)
    beta = np.zeros(norb, dtype=np.float64)
    apair = np.zeros((norb, norb), dtype=np.float64)
    bpair = np.zeros((norb, norb), dtype=np.float64)
    classes = {name: 0.0 for name in (
        "alpha_single", "beta_single", "alpha_alpha_double",
        "beta_beta_double", "alpha_beta_double", "other_connected")}
    class_start=time.perf_counter()
    class_names=_indexed_excitation_classes(result.candidate_determinants,core,norb)
    class_s=time.perf_counter()-class_start
    agg_s=0.0
    for det, weight, class_name in zip(result.candidate_determinants, weights,class_names):
        tick = time.perf_counter()
        ao = np.fromiter(((det.alpha >> p) & 1 for p in range(norb)), dtype=np.float64, count=norb)
        bo = np.fromiter(((det.beta >> p) & 1 for p in range(norb)), dtype=np.float64, count=norb)
        alpha += weight * ao
        beta += weight * bo
        apair += weight * np.outer(ao, ao)
        bpair += weight * np.outer(bo, bo)
        agg_s += time.perf_counter() - tick
        classes[class_name] += float(weight)
    if _timings is not None:
        _timings.update(occupation_pair_seconds=agg_s, excitation_classification_seconds=class_s)
    definition = (
        ("weight", "|r_D|^2 / sum_D |r_D|^2; all zeros when norm is zero"),
        ("moments", "weighted n_p and n_p*n_q, including diagonal p=q"),
        ("excitation_class", "minimum-rank core parent; deterministic alpha/beta tie-break"),
    )
    bare = {
        "schema_version": FEATURE_SCHEMA_VERSION,
        "hamiltonian_hash": hamiltonian_hash,
        "core_hash": hash_determinant_set(core),
        "norb": int(norb), "nelec": [int(nelec[0]), int(nelec[1])],
        "external_residual_norm": float(result.external_residual_norm),
        "alpha_marginals": alpha.tolist(), "beta_marginals": beta.tolist(),
        "alpha_pair_moments": apair.tolist(), "beta_pair_moments": bpair.tolist(),
        "excitation_class_weights": sorted(classes.items()),
        "feature_definition": definition,
    }
    raw = json.dumps(bare, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    digest = hashlib.sha256(b"residual-feature-artifact/v1\0" + raw).hexdigest()
    artifact = ResidualFeatureArtifact(
        schema_version=FEATURE_SCHEMA_VERSION, hamiltonian_hash=hamiltonian_hash,
        core_hash=hash_determinant_set(core), norb=int(norb),
        nelec=(int(nelec[0]), int(nelec[1])),
        external_residual_norm=float(result.external_residual_norm),
        alpha_marginals=tuple(float(x) for x in alpha),
        beta_marginals=tuple(float(x) for x in beta),
        alpha_pair_moments=tuple(tuple(float(x) for x in row) for row in apair),
        beta_pair_moments=tuple(tuple(float(x) for x in row) for row in bpair),
        excitation_class_weights=tuple((k, float(v)) for k, v in sorted(classes.items())),
        feature_definition=definition, feature_hash=digest,
    )
    validate_public_feature_payload(artifact.to_dict())
    return artifact

def compress_external_residual_profiled(*args, **kwargs):
    """Return canonical v1 artifact plus compression phase timings."""
    timings: dict[str, float] = {}
    start = time.perf_counter()
    artifact = compress_external_residual(*args, _timings=timings, **kwargs)
    timings["feature_compression_seconds"] = time.perf_counter() - start
    return artifact, timings
