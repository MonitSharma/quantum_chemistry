"""Unit test for Milestone 3b 4-Fe-Fragment SqDMRG sample decoding and pairing inference."""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(os.environ.get("QCHEM_REPO_ROOT", Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(ROOT / "scripts/fe4s4_swarm"))
sys.path.insert(0, str(ROOT / "research/4fe4s/hybrid/bs_sqd_zenodo/scripts"))

from frag4_sqdmrg import extract_fragment_seed  # noqa: E402


def test_fragment_seed_infers_ground_pairing_and_shuffle_destroys_it():
    # Synthetic 4 fragments of 9 orbitals each (36 total)
    frags = [list(range(9 * k, 9 * (k + 1))) for k in range(4)]
    # Synthetic Fe1-Fe2 (up) | Fe3-Fe4 (down) bitstrings:
    # Each fragment has 4 doubly-occupied ligands (local indices 5..8) + 5 Fe d orbitals (0..4).
    # In F0, F1: all 5 Fe d orbitals alpha-occupied (plus 1 beta on F0[0]) -> Sz > 0
    # In F2, F3: all 5 Fe d orbitals beta-occupied  (plus 1 alpha on F2[0]) -> Sz < 0
    ligs = [9 * k + j for k in range(4) for j in range(5, 9)]  # 16 ligands
    a_ref = sum(1 << o for o in ligs + list(range(0, 5)) + list(range(9, 14)) + [18])
    b_ref = sum(1 << o for o in ligs + list(range(18, 23)) + list(range(27, 32)) + [0])
    assert int(a_ref).bit_count() == 27 and int(b_ref).bit_count() == 27

    rng = np.random.default_rng(7)
    h1 = np.eye(36)
    g2 = np.zeros((36, 36, 36, 36))
    for i in range(36):
        for j in range(36):
            g2[i, j, j, i] = 0.05 * np.exp(-abs(i - j) / 4.0)

    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "samples.npz"
        np.savez_compressed(
            p,
            alphas=np.array([a_ref], dtype=np.int64),
            betas=np.array([b_ref], dtype=np.int64),
            counts=np.array([200], dtype=np.int64),
            fragments=np.array(frags, dtype=np.int64),
        )
        info = extract_fragment_seed(p, h1, g2, shuffle=False)
        assert info["inferred_pairing"] == "12_34", info["pair_scores"]
        assert info["in_sector_frac"] == 1.0
        assert sorted(info["order"]) == list(range(36))
        assert abs(sum(info["occ_total"]) - 54.0) < 1e-10

        info_shuf = extract_fragment_seed(p, h1, g2, shuffle=True, seed=99)
        # Shuffled samples should have flat ~1.5 total occupation per orbital (std << unshuffled)
        assert np.std(info_shuf["occ_total"]) < np.std(info["occ_total"]) * 0.5


if __name__ == "__main__":
    test_fragment_seed_infers_ground_pairing_and_shuffle_destroys_it()
    print("FRAG4 SQDMRG SEED TEST PASSED")
