import json

import numpy as np
import pytest

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.external_residual import ExternalResidualResult
from chemistry.budget_sqd.residual_features import (
    compress_external_residual, validate_public_feature_payload,
)


def _fixture():
    core = [get_hf_determinant(2, 2)]
    candidates = [Determinant.from_occ_list([0, 2], [0, 1]),
                  Determinant.from_occ_list([1, 2], [0, 1]),
                  Determinant.from_occ_list([0, 1], [0, 2])]
    couplings = np.array([1.0, 2.0, 1.0])
    result = ExternalResidualResult(0., float(np.linalg.norm(couplings)),
                                    float(np.linalg.norm(couplings)), 3,
                                    tuple(candidates), couplings)
    return core, candidates, couplings, result


def test_residual_features_match_direct_weighted_moments_and_hash():
    core, candidates, coupling, result = _fixture()
    artifact = compress_external_residual(result, core, norb=4, nelec=(2, 2),
                                          hamiltonian_hash="ham")
    weights = coupling**2 / np.sum(coupling**2)
    occ_a = np.array([[(d.alpha >> p) & 1 for p in range(4)] for d in candidates])
    occ_b = np.array([[(d.beta >> p) & 1 for p in range(4)] for d in candidates])
    assert np.allclose(artifact.alpha_marginals, weights @ occ_a)
    assert np.allclose(artifact.beta_marginals, weights @ occ_b)
    assert np.allclose(artifact.alpha_pair_moments, np.einsum("d,di,dj->ij", weights, occ_a, occ_a))
    assert np.allclose(artifact.beta_pair_moments, np.einsum("d,di,dj->ij", weights, occ_b, occ_b))
    assert np.isclose(sum(v for _, v in artifact.excitation_class_weights), 1.)
    assert artifact.feature_hash == compress_external_residual(result, core, norb=4,
        nelec=(2, 2), hamiltonian_hash="ham").feature_hash
    payload = artifact.to_dict()
    assert "candidate_determinants" not in json.dumps(payload)
    assert "candidate_couplings" not in json.dumps(payload)


def test_zero_residual_and_forbidden_payload_handling():
    core = [get_hf_determinant(2, 2)]
    result = ExternalResidualResult(0., 0., 0., 0, (), np.zeros(0))
    artifact = compress_external_residual(result, core, norb=4, nelec=(2, 2))
    assert artifact.alpha_marginals == (0.,) * 4
    assert sum(v for _, v in artifact.excitation_class_weights) == 0.
    with pytest.raises(ValueError, match="privileged"):
        validate_public_feature_payload({"nested": {"candidate_couplings": [1.]}})
    with pytest.raises(ValueError, match="privileged"):
        validate_public_feature_payload({"metadata": {"oracle_determinant_rank": 2}})
