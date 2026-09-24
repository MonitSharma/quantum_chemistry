"""Feature-only classical proposer for the future RC-HSQD comparison."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from typing import Sequence

import numpy as np

from .determinants import Determinant
from .half_space import SpinString
from .half_space_decoder import SpinSampleStream
from .residual_features import ResidualFeatureArtifact
from .residual_move_scores import edge_score, normalized_move_weights


@dataclass(frozen=True)
class HalfSpaceProposal:
    alpha: SpinSampleStream
    beta: SpinSampleStream
    proposer_name: str
    proposer_hash: str
    seed: int


def _sample_feature_spin(reference_bits: Sequence[int], *, samples: int, norb: int,
                         nelec: int, marginal: tuple[float, ...],
                         pair_moments: tuple[tuple[float, ...], ...],
                         rng: np.random.Generator, features: ResidualFeatureArtifact | None = None,
                         spin: str | None = None,
                         reference_sequence: Sequence[int] | None = None) -> tuple[int, ...]:
    if not reference_bits:
        raise ValueError("at least one declared core reference spin string is required")
    if samples < 0:
        raise ValueError("samples must be non-negative")
    # The compatibility arguments remain for callers; scoring itself is shared
    # with the coherent circuit builder through edge_score().
    marginal_array = np.asarray(marginal, dtype=float)
    pair_array = np.asarray(pair_moments, dtype=float)
    output: list[int] = []
    if reference_sequence is not None and len(reference_sequence) != samples:
        raise ValueError("reference sequence length must equal samples")
    for index in range(samples):
        bits = int(reference_sequence[index] if reference_sequence is not None
                   else reference_bits[int(rng.integers(len(reference_bits)))])
        SpinString(bits).validate(norb, nelec)
        occupied = [p for p in range(norb) if (bits >> p) & 1]
        virtual = [p for p in range(norb) if not ((bits >> p) & 1)]
        if occupied and virtual:
            moves = [(i, j) for i in occupied for j in virtual]
            raw = ([edge_score(features, bits, spin or "", i, j) for i, j in moves]
                   if features is not None else
                   [(1.0 - marginal_array[i]) * (0.5 * marginal_array[j] + 0.5 *
                    (float(np.mean([pair_array[j, q] for q in occupied if q != i]))
                     if len(occupied) > 1 else 0.0)) for i, j in moves])
            scores = normalized_move_weights(raw)
            i, j = moves[int(rng.choice(len(moves), p=scores))]
            bits = bits ^ (1 << i) ^ (1 << j)
        SpinString(bits).validate(norb, nelec)
        output.append(bits)
    return tuple(output)


def propose_matched_feature_classical(
    features: ResidualFeatureArtifact,
    core: Sequence[Determinant],
    *,
    samples_per_spin: int,
    seed: int,
    reference_manifest=None,
) -> HalfSpaceProposal:
    """Sample particle-number-preserving spin strings using aggregate features.

    This API accepts only the public aggregate artifact and the frozen core.
    It has no parameter for ``ExternalResidualResult`` or determinant-level
    residual data.
    """
    if not isinstance(features, ResidualFeatureArtifact):
        raise TypeError("features must be a ResidualFeatureArtifact")
    if not core:
        raise ValueError("core cannot be empty")
    if features.norb <= 0 or len(features.alpha_marginals) != features.norb:
        raise ValueError("feature orbital dimensions are invalid")
    if len(features.beta_marginals) != features.norb:
        raise ValueError("feature beta dimension is invalid")
    for det in core:
        det.validate(features.norb, features.nelec)
    seed_sequence = np.random.SeedSequence(seed)
    a_seed, b_seed = (int(s.generate_state(1)[0]) for s in seed_sequence.spawn(2))
    a_refs = tuple(dict.fromkeys(d.alpha for d in core))
    b_refs = tuple(dict.fromkeys(d.beta for d in core))
    alpha_samples = _sample_feature_spin(
        a_refs, samples=samples_per_spin, norb=features.norb, nelec=features.nelec[0],
        marginal=features.alpha_marginals, pair_moments=features.alpha_pair_moments,
        rng=np.random.default_rng(a_seed), features=features, spin="alpha",
        reference_sequence=None if reference_manifest is None else reference_manifest.alpha)
    beta_samples = _sample_feature_spin(
        b_refs, samples=samples_per_spin, norb=features.norb, nelec=features.nelec[1],
        marginal=features.beta_marginals, pair_moments=features.beta_pair_moments,
        rng=np.random.default_rng(b_seed), features=features, spin="beta",
        reference_sequence=None if reference_manifest is None else reference_manifest.beta)
    metadata = (("feature_hash", features.feature_hash),
                ("core_hash", features.core_hash),
                ("moves_per_sample", 1),
                ("move_weight", "(1-marginal[source])*(0.5*marginal[target]+0.5*mean_pair_moment[target,other_occupied])"))
    alpha = SpinSampleStream("alpha", alpha_samples, seed, "matched_feature_classical", metadata)
    beta = SpinSampleStream("beta", beta_samples, seed, "matched_feature_classical", metadata)
    payload = {"version": "matched-feature-spin-swap-v1", "feature_hash": features.feature_hash,
               "core_hash": features.core_hash, "samples_per_spin": samples_per_spin,
               "seed": seed, "alpha_hash": alpha.stream_hash, "beta_hash": beta.stream_hash}
    phash = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return HalfSpaceProposal(alpha, beta, "matched_feature_classical", phash, seed)


def propose_sector_random(*, norb: int, nelec: tuple[int, int], samples_per_spin: int,
                          seed: int) -> HalfSpaceProposal:
    """Uniform random spin-string floor using seeded sampling without replacement per string."""
    if samples_per_spin < 0:
        raise ValueError("samples_per_spin must be non-negative")
    ss = np.random.SeedSequence(seed)
    sa, sb = (int(s.generate_state(1)[0]) for s in ss.spawn(2))
    def one(spin: str, n: int, child_seed: int) -> SpinSampleStream:
        rng = np.random.default_rng(child_seed)
        rows = []
        for _ in range(samples_per_spin):
            occ = rng.choice(norb, size=n, replace=False)
            rows.append(sum(1 << int(p) for p in occ))
        return SpinSampleStream(spin, tuple(rows), seed, "sector_random",
                                (("sampling", "uniform orbital subset"),))
    alpha = one("alpha", nelec[0], sa)
    beta = one("beta", nelec[1], sb)
    payload = {"version": "sector-random-v1", "norb": norb, "nelec": nelec,
               "samples_per_spin": samples_per_spin, "seed": seed,
               "alpha_hash": alpha.stream_hash, "beta_hash": beta.stream_hash}
    phash = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return HalfSpaceProposal(alpha, beta, "random", phash, seed)
