"""LUCJ-SQD smoke: CCSD-seeded LUCJ -> Guppy/HUGR -> Helios, with SQD post-processing.

Pipeline:  ffsim LUCJ (CCSD-seeded)  ->  Guppy/HUGR  ->  Helios-1SC (free) / Helios-1E
           ->  samples  ->  SQD energy vs FCI.

  python run_lucj_helios.py --local                          # free local validation only
  python run_lucj_helios.py --device Helios-1SC --max-cost 10   # free Helios compile check
  python run_lucj_helios.py --device Helios-1E --shots 200 --max-cost 60   # emulator smoke

Small system by default (H4/STO-3G, 8 qubits) to keep the smoke cheap.
"""
import os, sys, argparse, json
import numpy as np
from pyscf import gto, scf, ao2mo, fci
import ffsim
sys.path.insert(0, os.path.dirname(__file__))
from lucj import build_lucj
from lucj_to_guppy import build_lucj_hugr, lucj_qiskit_circuit, validate_local
from sqd_core import (bitstrings_to_ci_strs, filter_by_particle_number,
                      sqd_energy, hf_determinant)

PROJECT = "mettleq-chem-sqd"


def build_system(atom="H 0 0 0; H 0 0 1.23; H 0 0 2.46; H 0 0 3.69", basis="sto-3g",
                 n_reps=1, variant="S"):
    mol = gto.M(atom=atom, basis=basis, spin=0, verbose=0)
    mf = scf.RHF(mol).run()
    norb = mf.mo_coeff.shape[1]
    nelec = (mol.nelec[0], mol.nelec[1])
    h1e = mf.mo_coeff.T @ mf.get_hcore() @ mf.mo_coeff
    eri = ao2mo.restore(1, ao2mo.kernel(mol, mf.mo_coeff), norb)
    ecore = float(mol.energy_nuc())
    e_fci = float(fci.FCI(mf).kernel()[0])
    md = ffsim.MolecularData.from_scf(mf, active_space=None)
    md.run_ccsd(store_t1=True, store_t2=True)
    op, pairs = build_lucj(md.ccsd_t1, md.ccsd_t2, norb, n_reps=n_reps, variant=variant)
    return dict(h1e=h1e, eri=eri, ecore=ecore, norb=norb, nelec=nelec,
                e_fci=e_fci, e_hf=float(mf.e_tot), op=op, pairs=pairs)


def shots_to_sqd(shots, s):
    sa, sb = bitstrings_to_ci_strs(shots, s["norb"], order="alpha_then_beta")
    fa, fb = filter_by_particle_number(sa, sb, s["nelec"])
    valid = 100.0 * len(fa) / max(len(sa), 1)
    ha, hb = hf_determinant(s["norb"], s["nelec"])
    fa = np.concatenate([fa, ha]); fb = np.concatenate([fb, hb])
    e = sqd_energy(s["h1e"], s["eri"], s["norb"], s["nelec"], fa, fb, ecore=s["ecore"])
    return valid, int(len(np.unique(fa)) * len(np.unique(fb))), e


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", default=None)
    ap.add_argument("--local", action="store_true")
    ap.add_argument("--shots", type=int, default=200)
    ap.add_argument("--max-cost", type=float, default=None)
    ap.add_argument("--variant", default="S")
    ap.add_argument("--n-reps", type=int, default=1)
    args = ap.parse_args()

    s = build_system(n_reps=args.n_reps, variant=args.variant)
    print(f"H4 STO-3G ({sum(s['nelec'])}e,{s['norb']}o)  HF={s['e_hf']:.6f}  FCI={s['e_fci']:.6f}"
          f"  | LUCJ {args.variant} n_reps={args.n_reps}")

    if args.local or args.device is None:
        tqc = lucj_qiskit_circuit(s["op"], s["norb"], s["nelec"])
        n2q = sum(1 for i in tqc.data if i.operation.name == "cx")
        r = validate_local(tqc, s["h1e"], s["eri"], s["norb"], s["nelec"], s["ecore"])
        print(f"[LOCAL sim] 2q-gates={n2q} valid={r['valid_pct']}% dets={r['n_unique_dets']} "
              f"E_SQD={r['E_SQD']:.6f}  err_vs_FCI={r['E_SQD']-s['e_fci']:+.2e}")
        if args.local:
            return

    # --- Helios path via qnexus (Guppy/HUGR) ---
    import qnexus as qnx
    hugr_pkg, nq, n2q, tqc = build_lucj_hugr(s["op"], s["norb"], s["nelec"])
    print(f"[Guppy/HUGR] {nq} qubits, {n2q} cx (pre-Helios-fusion)")
    proj = qnx.projects.get_or_create(name=PROJECT)
    config = qnx.QuantinuumConfig(device_name=args.device)
    ref = qnx.hugr.upload(hugr_package=hugr_pkg, name="lucj_sqd_hugr", project=proj)
    kwargs = dict(programs=[ref], n_shots=[args.shots], backend_config=config,
                  name="lucj-sqd", project=proj, n_qubits=[nq])
    if args.max_cost is not None:
        kwargs["max_cost"] = [args.max_cost]
    results = qnx.execute(**kwargs)
    if args.device.endswith("SC") or not results:
        print(f"✅ {args.device}: LUCJ circuit compiled/validated on Helios (syntax check)."); return

    res = results[0]
    tags = [f"q{i:02d}" for i in range(nq)]
    shots = np.asarray([[int(dict(sh.entries).get(t, 0)) for t in tags]
                        for sh in (res.results if hasattr(res, "results") else res)], dtype=int)
    valid, ndet, e = shots_to_sqd(shots, s)
    out = {"device": args.device, "shots": args.shots, "variant": args.variant,
           "n2q_prefusion": n2q, "valid_config_pct": round(valid, 1), "n_unique_dets": ndet,
           "E_SQD": e, "E_FCI": s["e_fci"], "err_vs_FCI": e - s["e_fci"]}
    outdir = os.path.join(os.path.dirname(__file__), "..", "..", "results")
    os.makedirs(outdir, exist_ok=True)
    json.dump(out, open(os.path.join(outdir, f"lucj_{args.device}_{args.shots}.json"), "w"), indent=2)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
