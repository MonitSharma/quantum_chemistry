"""Shared aggregate-feature score for occupied-to-virtual spin moves."""
from __future__ import annotations
from typing import Sequence
import numpy as np
from .residual_features import ResidualFeatureArtifact

def edge_score(features: ResidualFeatureArtifact, reference_bits: int, spin: str,
               source: int, target: int) -> float:
    """Return the preregistered move score using aggregate features only."""
    if not isinstance(features, ResidualFeatureArtifact):
        raise TypeError("features must be a ResidualFeatureArtifact")
    if spin not in {"alpha", "beta"}:
        raise ValueError("spin must be alpha or beta")
    if not (0 <= source < features.norb and 0 <= target < features.norb):
        raise ValueError("orbital index out of range")
    if source == target or not (reference_bits >> source) & 1 or (reference_bits >> target) & 1:
        raise ValueError("edge must connect an occupied source to virtual target")
    marginal = np.asarray(features.alpha_marginals if spin == "alpha" else features.beta_marginals)
    pair = np.asarray(features.alpha_pair_moments if spin == "alpha" else features.beta_pair_moments)
    occupied = [q for q in range(features.norb) if (reference_bits >> q) & 1 and q != source]
    support = float(np.mean([pair[target, q] for q in occupied])) if occupied else 0.0
    return float((1.0 - marginal[source]) * (0.5 * marginal[target] + 0.5 * support))

def normalized_move_weights(scores: Sequence[float]) -> np.ndarray:
    values = np.maximum(np.asarray(scores, dtype=float), 1e-12)
    return values / values.sum()
