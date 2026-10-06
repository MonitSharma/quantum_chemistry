import numpy as np

from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.half_space import (
    SpinString, combine_spin_strings, enumerate_spin_strings,
    is_valid_spin_string, split_joint_determinant,
)


def test_randomized_joint_spin_roundtrips_and_sector():
    rng = np.random.default_rng(28)
    for _ in range(100):
        a = rng.choice(8, 3, replace=False)
        b = rng.choice(8, 2, replace=False)
        det = Determinant.from_occ_list(a.tolist(), b.tolist())
        alpha, beta = split_joint_determinant(det, 8, (3, 2))
        assert combine_spin_strings(alpha, beta, 8, (3, 2)) == det
        assert alpha.to_bitstring(8).count("1") == 3
        assert beta.to_bitstring(8).count("1") == 2


def test_sector_validation_and_enumeration():
    strings = enumerate_spin_strings(5, 2)
    assert len(strings) == 10
    assert all(is_valid_spin_string(s, 5, 2) for s in strings)
    assert not is_valid_spin_string(0b111, 5, 2)
    try:
        SpinString(0b100000).validate(5, 2)
        assert False
    except ValueError:
        pass
