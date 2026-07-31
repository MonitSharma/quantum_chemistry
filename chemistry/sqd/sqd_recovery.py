"""Open-shell S-CORE recovery (qiskit-addon-sqd) for noisy Helios samples.

Hardware noise breaks particle number in a large fraction of shots (we measured
~66% invalid on Helios-1E). Plain postselection throws those away; **self-consistent
configuration recovery (S-CORE)** instead flips the noise-corrupted bits back toward
the ground-state occupancy distribution, recovering useful determinants. This is the
open-shell / spin-targeted variant needed for transition-metal (Fe-S) systems.

Convention bridge: our shots are (n, 2*norb), bit i = qubit i, qubit i = alpha
orbital i (i<norb), qubit norb+i = beta orbital i. qiskit-addon-sqd expects a bool
matrix with columns [beta_{norb-1..0} | alpha_{norb-1..0}] (little-endian). We remap
and verify against the HF determinant giving the HF energy.
"""
from __future__ import annotations
import numpy as np
from qiskit_addon_sqd.fermion import solve_fermion, recover_configurations


def shots_to_bool_matrix(shots, norb):
    shots = np.asarray(shots, dtype=int)
    alpha = shots[:, :norb]
    beta = shots[:, norb:2 * norb]
    return np.hstack([beta[:, ::-1], alpha[:, ::-1]]).astype(bool)


def hf_bool_row(norb, nelec):
    na, nb = nelec
    a = np.zeros(norb, dtype=int); a[:na] = 1
    b = np.zeros(norb, dtype=int); b[:nb] = 1
    return np.hstack([b[::-1], a[::-1]]).astype(bool)


def score_recovery(shots, h1e, eri, norb, nelec, ecore=0.0, spin_sq=0.0,
                   n_iter=5, seed=0, initialization="hf", determinant_cap=None):
    """Run S-CORE from raw (noisy) shots; return the recovered SQD energy + history."""
    na, nb = nelec
    X = shots_to_bool_matrix(shots, norb)
    _, counts = np.unique(X, axis=0, return_counts=True)  # (kept for reference)
    probs = np.ones(len(X)) / len(X)
    if initialization == "hf":
        # initial occupancy guess = Hartree-Fock (lowest na alpha, nb beta occupied)
        occ_a = np.zeros(norb); occ_a[:na] = 1.0
        occ_b = np.zeros(norb); occ_b[:nb] = 1.0
    else:
        # fallback to uniform if non-HF is specified for some reason
        occ_a = np.ones(norb) * (na / norb)
        occ_b = np.ones(norb) * (nb / norb)
        
    occs = (occ_a, occ_b)
    e_hist = []
    subspace = None
    for _ in range(n_iter):
        # (1) recover ALL raw shots to valid particle number using current occupancies
        rec, _ = recover_configurations(X, probs, occs, na, nb, rand_seed=seed)
        subspace, counts = np.unique(rec, axis=0, return_counts=True)
        
        if determinant_cap is not None and len(subspace) > determinant_cap:
            # Truncate to top-K most frequently sampled configurations
            sort_idx = np.argsort(-counts)
            subspace = subspace[sort_idx][:determinant_cap]
            
        # (2) diagonalize in the recovered (all-valid) subspace, update occupancies
        e, sci, occs, spin = solve_fermion(subspace, h1e, eri,
                                           open_shell=True, spin_sq=spin_sq)
        e_hist.append(e + ecore)
    return e_hist[-1], [float(x) for x in e_hist], len(subspace)


# ---------------- self-test: recovery beats postselection on noisy samples ----
if __name__ == "__main__":
    import os, sys
    sys.path.insert(0, os.path.dirname(__file__))
    from pyscf import gto, scf, ao2mo, fci
    import ffsim
    from lucj import build_lucj
    from lucj_to_guppy import lucj_qiskit_circuit
    from sqd_core import bitstrings_to_ci_strs, filter_by_particle_number, sqd_energy, hf_determinant
    from qiskit import QuantumCircuit
    from pytket.extensions.qiskit import AerBackend, qiskit_to_tk

    # H4 system + CCSD-seeded LUCJ
    mol = gto.M(atom="H 0 0 0; H 0 0 1.23; H 0 0 2.46; H 0 0 3.69", basis="sto-3g", verbose=0)
    mf = scf.RHF(mol).run(); norb = mf.mo_coeff.shape[1]; nelec = mol.nelec
    h1e = mf.mo_coeff.T @ mf.get_hcore() @ mf.mo_coeff
    eri = ao2mo.restore(1, ao2mo.kernel(mol, mf.mo_coeff), norb)
    ecore = float(mol.energy_nuc()); e_fci = float(fci.FCI(mf).kernel()[0])
    md = ffsim.MolecularData.from_scf(mf); md.run_ccsd(store_t1=True, store_t2=True)
    op, _ = build_lucj(md.ccsd_t1, md.ccsd_t2, norb, n_reps=2, variant="D2")
    tqc = lucj_qiskit_circuit(op, norb, nelec); mc = tqc.copy(); mc.measure_all()
    backend = AerBackend(); comp = backend.get_compiled_circuit(qiskit_to_tk(mc))
    # FEW shots + heavy noise = the regime where postselection starves but S-CORE recovers
    clean = np.asarray(backend.get_result(backend.process_circuit(comp, n_shots=300, seed=1)).get_shots())

    # convention check: HF row -> HF energy
    e_hf_chk, *_ = solve_fermion(hf_bool_row(norb, nelec)[None, :], h1e, eri, open_shell=True, spin_sq=0.0)
    print(f"H4 STO-3G  HF={mf.e_tot:.6f}  FCI={e_fci:.6f}  | conv-check HF-det E={e_hf_chk+ecore:.6f}")

    # inject bit-flip noise -> ~2/3 invalid (mimics Helios-1E)
    rng = np.random.default_rng(0); noisy = clean.copy()
    flip = rng.random(noisy.shape) < 0.11
    noisy = np.where(flip, 1 - noisy, noisy)
    sa, sb = bitstrings_to_ci_strs(noisy, norb, order="alpha_then_beta")
    fa, fb = filter_by_particle_number(sa, sb, nelec)
    valid = 100.0 * len(fa) / len(sa)

    # (a) plain postselection
    ha, hb = hf_determinant(norb, nelec)
    fa2 = np.concatenate([fa, ha]); fb2 = np.concatenate([fb, hb])
    e_ps = sqd_energy(h1e, eri, norb, nelec, fa2, fb2, ecore=ecore)
    # (b) S-CORE recovery
    e_score, hist, dim = score_recovery(noisy, h1e, eri, norb, nelec, ecore=ecore, n_iter=4)
    print(f"noisy shots: valid={valid:.0f}%")
    print(f"  postselection   E={e_ps:.6f}  err_vs_FCI={e_ps-e_fci:+.2e}")
    print(f"  S-CORE recovery E={e_score:.6f}  err_vs_FCI={e_score-e_fci:+.2e}  (subspace {dim})")
