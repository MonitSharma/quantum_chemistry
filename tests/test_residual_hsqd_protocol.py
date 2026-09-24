import numpy as np

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.external_residual import ExternalResidualResult
from chemistry.budget_sqd.half_space_decoder import decode_half_space
from chemistry.budget_sqd.matched_feature_proposer import propose_matched_feature_classical
from chemistry.budget_sqd.residual_features import compress_external_residual
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace


def test_shared_decoder_and_variational_monotonicity_on_toy_diagonal_hamiltonian():
    core = [get_hf_determinant(1, 1)]
    ext_det = Determinant.from_occ_list([1], [1])
    ext = ExternalResidualResult(0., 1., 1., 1, (ext_det,), np.array([1.]))
    feat = compress_external_residual(ext, core, norb=2, nelec=(1, 1))
    proposals = propose_matched_feature_classical(feat, core, samples_per_spin=40, seed=5)
    result = decode_half_space(proposals.alpha, proposals.beta, core, norb=2,
                               nelec=(1, 1), B=1, pair_candidate_cap=100)
    h = np.diag([-1., 1.])
    eri = np.zeros((2, 2, 2, 2))
    base = solve_exact_joint_subspace(core, h, eri, 0., (1, 1))
    augmented = solve_exact_joint_subspace(core + list(result.additions), h, eri, 0., (1, 1))
    assert augmented.variational_energy <= base.variational_energy + 1e-10
    # All proposers call the same decoder API and carry streams, not joint supports.
    assert result.requested_B == 1
