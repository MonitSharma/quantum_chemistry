"""Reduced-model tuning driver (FREE — local simulator, no HQC).

For a nested reduced active space, sweep the campaign's knobs and report SQD energy
vs the exact FCI reference:

    variant  {S, D1, D2}
  x noise    {noiseless, bit-flip p}         (Helios-1E gives the real noise; local
                                               bit-flip is a free proxy for tuning)
  x shots    {100, 500, 1000, ...}
  x recovery {postselection, open-shell S-CORE}

This is Phase 3 of docs/CAMPAIGN_WORKPLAN.md: it decides S-CORE settings, D1/D2 density,
shot counts and whether dense pays — BEFORE any hardware HQC is spent. Same LUCJ ->
Guppy -> Helios pipeline; only the backend differs (local AerBackend here).

    python run_reduced.py --ncas 6 --nelecas 6 --noise 0.03
"""
import os, sys, json, argparse
import numpy as np
from pyscf import gto, scf, mcscf, ao2mo
import ffsim
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "sqd"))
from lucj import build_lucj
from lucj_to_guppy import lucj_qiskit_circuit
from sqd_core import (bitstrings_to_ci_strs, filter_by_particle_number,
                      sqd_energy, hf_determinant)
from sqd_recovery import score_recovery



def build_reduced_system(atom, basis, ncas, nelecas):
    """Nested reduced active space via pyscf CASCI (frontier window). Returns
    pyscf-convention integrals + FCI ref + CCSD amplitudes (ffsim, same orbitals)."""
    mol = gto.M(atom=atom, basis=basis, verbose=0)
    mf = scf.RHF(mol).run()
    ncore = (mol.nelectron - nelecas) // 2
    active = list(range(ncore, ncore + ncas))
    mc = mcscf.CASCI(mf, ncas, nelecas); mc.kernel()
    h1e, ecore = mc.get_h1eff()
    eri = ao2mo.restore(1, mc.get_h2eff(), ncas)
    md = ffsim.MolecularData.from_scf(mf, active_space=active)
    md.run_ccsd(store_t1=True, store_t2=True)
    return dict(h1e=np.asarray(h1e), eri=np.asarray(eri), ecore=float(ecore),
                norb=ncas, nelec=(nelecas // 2, nelecas // 2), e_fci=float(mc.e_tot),
                e_hf=float(mf.e_tot), t1=md.ccsd_t1, t2=md.ccsd_t2)


def sample(tqc, n_shots, seed=1, target="nvidia"):
    import qiskit
    import cudaq
    import numpy as np
    from cudaq_bridge import qiskit_to_cudaq
    
    tqc_copy = tqc.copy()
    tqc_copy.measure_all()
    
    # Transpile to basic gates supported by CUDA-Q
    tqc_transpiled = qiskit.transpile(tqc_copy, basis_gates=['rx', 'ry', 'rz', 'cx', 'h', 'x', 'y', 'z', 's', 'sdg', 't', 'tdg'])
    
    # Build kernel
    kernel = qiskit_to_cudaq(tqc_transpiled)
    cudaq.set_target(target)
    # CUDA-Q controls the quantum sampling stream on exact statevector
    # targets. cuTensorNet-MPS does not currently guarantee seed control, so
    # its seed is recorded only through the deterministic post-hoc shuffle.
    if target != "tensornet-mps":
        cudaq.set_random_seed(seed)
    
    # Execute sample
    result = cudaq.sample(kernel, shots_count=n_shots)
    
    # Reconstruct shots array from histogram
    arr = []
    for bitstring, count in result.items():
        bits = [int(b) for b in reversed(bitstring)]
        for _ in range(count):
            arr.append(bits)
            
    # Shuffle the array to simulate chronological measurement
    np.random.default_rng(seed).shuffle(arr)
    
    return np.asarray(arr, dtype=np.int8)


def inject_bitflip(shots, p, seed=0):
    if p <= 0:
        return shots
    rng = np.random.default_rng(seed)
    flip = rng.random(shots.shape) < p
    return np.where(flip, 1 - shots, shots)


def postselect_energy(shots, s):
    sa, sb = bitstrings_to_ci_strs(shots, s["norb"], order="alpha_then_beta")
    fa, fb = filter_by_particle_number(sa, sb, s["nelec"])
    valid = 100.0 * len(fa) / max(len(sa), 1)
    ha, hb = hf_determinant(s["norb"], s["nelec"])
    fa = np.concatenate([fa, ha]); fb = np.concatenate([fb, hb])
    return sqd_energy(s["h1e"], s["eri"], s["norb"], s["nelec"], fa, fb, ecore=s["ecore"]), valid


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--atom", default="N 0 0 0; N 0 0 1.1")
    ap.add_argument("--basis", default="6-31g")
    ap.add_argument("--fcidump", default=None,
                    help="downfold a large FCIDUMP (e.g. 4Fe-4S) to CAS(ncas) instead of a molecule")
    ap.add_argument("--ncas", type=int, default=6)
    ap.add_argument("--nelecas", type=int, default=6)
    ap.add_argument("--n-reps", type=int, default=2)
    ap.add_argument("--noise", type=float, default=0.03, help="local bit-flip p (0=noiseless)")
    ap.add_argument("--shots", type=int, nargs="+", default=[200, 1000, 4000])
    ap.add_argument("--variants", nargs="+", default=["S", "D1", "D2"])
    args = ap.parse_args()

    if args.fcidump:
        from downfold import downfold_fcidump
        s = downfold_fcidump(args.fcidump, args.ncas, args.nelecas)
        label = f"{os.path.basename(args.fcidump)} (downfolded)"
    else:
        s = build_reduced_system(args.atom, args.basis, args.ncas, args.nelecas)
        label = f"{args.atom} / {args.basis}"
    nq = 2 * s["norb"]
    print(f"Reduced model: {label}  CAS({sum(s['nelec'])}e,{s['norb']}o) "
          f"= {nq} qubits  HF={s['e_hf']:.6f}  FCI={s['e_fci']:.6f}")
    print(f"{'variant':>7} {'noise':>6} {'shots':>6} {'method':>11} {'valid%':>7} "
          f"{'E_SQD':>12} {'err_mHa':>9}")
    rows = []
    for v in args.variants:
        op, pairs = build_lucj(s["t1"], s["t2"], s["norb"], n_reps=args.n_reps, variant=v)
        tqc = lucj_qiskit_circuit(op, s["norb"], s["nelec"])
        n2q = sum(1 for i in tqc.data if i.operation.name == "cx")
        clean = sample(tqc, max(args.shots))
        for noise in ([0.0, args.noise] if args.noise > 0 else [0.0]):
            noisy = inject_bitflip(clean, noise)
            for nsh in args.shots:
                sub = noisy[:nsh]
                e_ps, valid = postselect_energy(sub, s)
                rows.append(dict(variant=v, n2q=n2q, noise=noise, shots=nsh,
                                 method="postselect", valid=round(valid, 1),
                                 E_SQD=e_ps, err_mHa=(e_ps - s["e_fci"]) * 1e3))
                print(f"{v:>7} {noise:>6.2f} {nsh:>6} {'postselect':>11} {valid:>6.1f}% "
                      f"{e_ps:>12.6f} {(e_ps-s['e_fci'])*1e3:>9.3f}")
                if noise > 0:  # S-CORE only matters when there is noise to recover from
                    e_sc, _, dim = score_recovery(sub, s["h1e"], s["eri"], s["norb"],
                                                  s["nelec"], ecore=s["ecore"], n_iter=3)
                    rows.append(dict(variant=v, n2q=n2q, noise=noise, shots=nsh,
                                     method="s-core", valid=round(valid, 1),
                                     E_SQD=e_sc, err_mHa=(e_sc - s["e_fci"]) * 1e3))
                    print(f"{v:>7} {noise:>6.2f} {nsh:>6} {'s-core':>11} {'':>7} "
                          f"{e_sc:>12.6f} {(e_sc-s['e_fci'])*1e3:>9.3f}")
    outdir = os.path.join(os.path.dirname(__file__), "..", "..", "results")
    os.makedirs(outdir, exist_ok=True)
    tag = "4fe4s" if args.fcidump else args.basis
    out = os.path.join(outdir, f"reduced_{tag}_{s['norb']}o.json")
    json.dump({"system": {k: s[k] for k in ("norb", "nelec", "e_fci", "e_hf")},
               "rows": rows}, open(out, "w"), indent=2, default=str)
    print("wrote", out)


if __name__ == "__main__":
    main()
