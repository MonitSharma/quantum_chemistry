import inspect
import numpy as np

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.external_residual import ExternalResidualResult
from chemistry.budget_sqd.matched_feature_proposer import (
    propose_matched_feature_classical, propose_sector_random,
)
from chemistry.budget_sqd.residual_features import compress_external_residual


def test_feature_proposer_is_seeded_sector_valid_and_does_not_accept_raw_residual():
    core = [get_hf_determinant(2, 2)]
    ext = ExternalResidualResult(0., 1., 1., 1,
        (Determinant.from_occ_list([0, 2], [0, 1]),), np.array([1.]))
    feat = compress_external_residual(ext, core, norb=4, nelec=(2, 2))
    first = propose_matched_feature_classical(feat, core, samples_per_spin=50, seed=4)
    again = propose_matched_feature_classical(feat, core, samples_per_spin=50, seed=4)
    assert first.proposer_hash == again.proposer_hash
    assert all(x.bit_count() == 2 for x in first.alpha.samples + first.beta.samples)
    assert "ExternalResidualResult" not in str(inspect.signature(propose_matched_feature_classical))
    random = propose_sector_random(norb=4, nelec=(2, 2), samples_per_spin=50, seed=4)
    assert all(x.bit_count() == 2 for x in random.alpha.samples + random.beta.samples)
