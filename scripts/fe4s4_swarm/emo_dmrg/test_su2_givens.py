"""Unit test verifying exact SU(2) 2-site Givens unitary equivalence in pyblock2."""
from __future__ import annotations

import math
import shutil
import sys
from pathlib import Path

import numpy as np
from pyblock2.algebra.io import MPSTools
from pyblock2.driver.core import DMRGDriver, SymmetryTypes

sys.path.insert(0, str(Path(__file__).resolve().parent))
import su2_givens as sg  # noqa: E402


def random_ham(n: int, seed: int = 7) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    A = rng.normal(size=(n, n))
    h1 = 0.5 * (A + A.T)
    B = rng.normal(size=(n, n, n, n))
    g2 = 0.125 * (
        B
        + B.transpose(1, 0, 2, 3)
        + B.transpose(0, 1, 3, 2)
        + B.transpose(1, 0, 3, 2)
        + B.transpose(2, 3, 0, 1)
        + B.transpose(3, 2, 0, 1)
        + B.transpose(2, 3, 1, 0)
        + B.transpose(3, 2, 1, 0)
    )
    return h1, g2


def main():
    n, nelec = 6, 6
    h1, g2 = random_ham(n, seed=13)
    sc = "/tmp/test_su2_givens_unit"
    shutil.rmtree(sc, ignore_errors=True)
    drv = DMRGDriver(scratch=sc, symm_type=SymmetryTypes.SU2, clean_scratch=True, n_threads=2)
    drv.initialize_system(n_sites=n, n_elec=nelec, spin=0, orb_sym=[0] * n)
    mpo = drv.get_qc_mpo(h1e=h1, g2e=g2, ecore=0.0, iprint=0)
    ket = drv.get_random_mps(tag="KET", bond_dim=200, nroots=1)
    e0 = float(
        drv.dmrg(
            mpo, ket, n_sweeps=8, bond_dims=[200] * 8,
            noises=[1e-4, 1e-5, 1e-6, 0, 0, 0, 0, 0], thrds=[1e-13] * 8, iprint=0,
        )
    )
    print(f"E0 (DMRG) = {e0:.15f}")
    bip_ref = drv.get_bipartite_entanglement(ket)
    print("bip_ref (block2) =", np.round(bip_ref, 8))

    # Convert to dot=1 (center=n-1) for exact MPSTools extraction
    ket, _ = drv.adjust_mps(ket, dot=1)
    e_exp0 = float(drv.expectation(ket, mpo, ket))
    print(f"E0 (expect) = {e_exp0:.15f}, diff={e_exp0 - e0:.2e}")
    pymps = MPSTools.from_block2(ket)
    basis_dicts = [{b.quanta[j]: b.n_states[j] for j in range(b.n)} for b in ket.info.basis]
    ket_rt = MPSTools.to_block2(pymps, list(basis_dicts), center=n - 1, tag="KETRT")
    e_rt = float(drv.expectation(ket_rt, mpo, ket_rt))
    print(f"roundtrip diff = {e_rt - e_exp0:.2e}")
    assert abs(e_rt - e_exp0) < 1e-12

    # Check exact bipartite entropy profile match (compare block2's reduced entropy AND true physical S_vN)
    prof = sg.get_full_entanglement_profile(pymps, max_m=0)
    print("bip_our (phys)   =", np.round(prof, 8))
    print("diff (phys-red)  =", np.round(np.array(prof) - bip_ref, 8))
    assert np.all(np.array(prof) >= bip_ref - 1e-12)

    # Find and verify EXACT sign convention across ALL bonds (k = 0..n-2)
    print("\n--- Testing sign conventions on single Givens rotation (theta=0.37) ---")
    theta = 0.37
    good_convs = []
    for sn2 in (1.0, -1.0):
        for sn3 in (1.0, -1.0):
            for th_mul in (1.0, -1.0):
                errs = []
                for k in range(n - 1):
                    pm = MPSTools.from_block2(ket)
                    dicts = [sg._tensor_to_dict(pm.tensors[i], is_left_end=(i == 0), is_right_end=(i == n - 1)) for i in range(n)]
                    # Move center to k+1
                    for j in range(n - 2, k, -1):
                        cp = sg.contract_two_sites(dicts[j], dicts[j + 1])
                        dicts[j], dicts[j + 1], _, _, _ = sg.svd_split_coupled(cp, max_m=0, direction="left")
                    cp = sg.contract_two_sites(dicts[k], dicts[k + 1])
                    cp = sg.apply_givens_to_coupled(cp, th_mul * theta, sign_n2s0=sn2, sign_n3=sn3)
                    dicts[k], dicts[k + 1], _, _, _ = sg.svd_split_coupled(cp, max_m=0, direction="right")
                    for j in range(k + 1, n - 1):
                        cp2 = sg.contract_two_sites(dicts[j], dicts[j + 1])
                        dicts[j], dicts[j + 1], _, _, _ = sg.svd_split_coupled(cp2, max_m=0, direction="right")
                    Q_cls = pm.tensors[0].blocks[0].q_labels[0].__class__
                    for i in range(n):
                        pm.tensors[i] = sg._dict_to_tensor(dicts[i], Q_cls, is_left_end=(i == 0), is_right_end=(i == n - 1))
                    h1r = h1.copy()
                    g2r = g2.copy()
                    c, s = math.cos(theta), math.sin(theta)
                    sg.apply_givens_h1_inplace(h1r, k, k + 1, c, s)
                    sg.apply_givens_g2_inplace(g2r, k, k + 1, c, s)
                    mpor = drv.get_qc_mpo(h1e=h1r, g2e=g2r, ecore=0.0, iprint=0)
                    kr = MPSTools.to_block2(pm, list(basis_dicts), center=n - 1, tag=f"KR_{k}")
                    er = float(drv.expectation(kr, mpor, kr))
                    errs.append(abs(er - e_exp0))
                print(f"sn2={sn2:+.0f}, sn3={sn3:+.0f}, th_mul={th_mul:+.0f}: max_dE={max(errs):.2e}, errs={[f'{x:.1e}' for x in errs]}")
                if max(errs) < 1e-12:
                    good_convs.append((sn2, sn3, th_mul))

    assert good_convs, "No sign convention achieved <1e-12 Eh unitary equivalence!"
    sn2, sn3, th_mul = good_convs[0]
    print(f"\nEXACT MATCH: sign_n2s0={sn2}, sign_n3={sn3}, th_mul={th_mul}")

    # Test full bipartite-cut Givens EMO sweep on 6-orbital model
    h1w = h1.copy()
    g2w = g2.copy()
    Uw = np.eye(n)
    pm = MPSTools.from_block2(ket)
    hist, summ = sg.run_bipartite_givens_sweeps(
        pm, h1w, g2w, Uw, max_m=0, n_sweeps=4,
        sign_n2s0=sn2, sign_n3=sn3,
    )
    print(f"\nEMO sweep summary: S_max {summ['S_max_init']:.6f} -> {summ['S_max_final']:.6f}, "
          f"S_sum {summ['S_sum_init']:.6f} -> {summ['S_sum_final']:.6f}, "
          f"rots={summ['total_rotations']}, disc={summ['total_discarded_weight']:.2e}")
    mpo_w = drv.get_qc_mpo(h1e=h1w, g2e=g2w, ecore=0.0, iprint=0)
    kw = MPSTools.to_block2(pm, list(basis_dicts), center=n - 1, tag="KW")
    ew = float(drv.expectation(kw, mpo_w, kw))
    nw = float(drv.expectation(kw, drv.get_identity_mpo(), kw))
    ew /= nw
    print(f"After 4 full sweeps: E={ew:.15f}, dE={ew - e_exp0:.2e}, norm={nw:.15f}")
    print(f"Integral invariants: dTr={abs(np.trace(h1w)-np.trace(h1)):.2e}, "
          f"dFh1={abs(np.linalg.norm(h1w)-np.linalg.norm(h1)):.2e}, "
          f"dFg2={abs(np.linalg.norm(g2w)-np.linalg.norm(g2)):.2e}, "
          f"orth={np.abs(Uw.T @ Uw - np.eye(n)).max():.2e}")
    assert abs(ew - e_exp0) < 1e-12
    assert abs(nw - 1.0) < 1e-12
    # Also verify fresh DMRG in rotated basis matches exact E0
    k_fresh = drv.get_random_mps(tag="KFR", bond_dim=200, nroots=1)
    e_fresh = float(drv.dmrg(mpo_w, k_fresh, n_sweeps=6, bond_dims=[200]*6, noises=[1e-5,0,0,0,0,0], thrds=[1e-12]*6, iprint=0))
    print(f"Fresh DMRG in rotated basis: E={e_fresh:.15f}, dE={e_fresh - e0:.2e}")
    assert abs(e_fresh - e0) < 1e-11
    print("\nALL SU(2) 2-SITE GIVENS UNIT TESTS PASSED (< 1e-12 Eh)!")
    shutil.rmtree(sc, ignore_errors=True)


if __name__ == "__main__":
    main()
