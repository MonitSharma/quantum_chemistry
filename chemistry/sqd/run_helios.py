"""SQD on Quantinuum Helios (emulator Helios-1E, then hardware) via Nexus.

Identical pipeline to run_local_sim.py — only the backend changes. Run the
one-time interactive login first (opens a browser):

    python -c "import qnexus; qnexus.login()"

Then:
    python run_helios.py --device Helios-1E --shots 4000        # emulator
    python run_helios.py --device Helios-1E --list-devices      # confirm exact name
    python run_helios.py --device Helios-1  --shots 2000        # hardware (uses credits!)

The emulator device name may differ in your Nexus project (e.g. 'Helios-1E',
'H2-1E'); use --list-devices to confirm before submitting. Hardware runs consume
Quantinuum credits — keep shots modest and only after emulator validation.
"""
import os, sys, argparse, json
import numpy as np
from pyscf import gto, scf, mcscf, ao2mo
sys.path.insert(0, os.path.dirname(__file__))
from ansatz import build_correlated_ansatz
from sqd_core import (bitstrings_to_ci_strs, filter_by_particle_number,
                      sqd_energy, hf_determinant)
from pytket.extensions.quantinuum import QuantinuumBackend


def get_active_space(bond=1.6, ncas=6, nelecas=6, basis="sto-3g"):
    mol = gto.M(atom=f"N 0 0 0; N 0 0 {bond}", basis=basis, spin=0, verbose=0)
    mf = scf.RHF(mol).run()
    mc = mcscf.CASCI(mf, ncas, nelecas); mc.kernel()
    h1e, ecore = mc.get_h1eff()
    eri = ao2mo.restore(1, mc.get_h2eff(), ncas)
    return mc.e_tot, h1e, eri, ecore, ncas, (nelecas // 2, nelecas // 2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", default="Helios-1E")
    ap.add_argument("--shots", type=int, default=4000)
    ap.add_argument("--depth", type=int, default=2)
    ap.add_argument("--list-devices", action="store_true")
    ap.add_argument("--outdir", default=os.path.join(os.path.dirname(__file__), "..", "..", "results"))
    args = ap.parse_args()

    if args.list_devices:
        for d in QuantinuumBackend.available_devices():
            print(f"  {d.device_name:20s} n_qubits={d.n_nodes}")
        return

    e_fci, h1e, eri, ecore, norb, nelec = get_active_space()
    circ, npar = build_correlated_ansatz(norb, nelec, depth=args.depth, seed=1)

    backend = QuantinuumBackend(device_name=args.device)
    # cost estimate BEFORE submitting to hardware (avoids surprise credit spend)
    compiled = backend.get_compiled_circuit(circ, optimisation_level=2)
    n2q = compiled.n_2qb_gates()
    print(f"device={args.device}  ansatz params={npar}  2q-gates={n2q}  depth={compiled.depth()}")
    try:
        cost = backend.cost(compiled, n_shots=args.shots)
        print(f"estimated cost (HQC): {cost}")
    except Exception as e:
        print(f"(cost estimate unavailable: {e})")

    handle = backend.process_circuit(compiled, n_shots=args.shots)
    shots = np.asarray(backend.get_result(handle).get_shots())

    sa, sb = bitstrings_to_ci_strs(shots, norb, order="alpha_then_beta")
    fa, fb = filter_by_particle_number(sa, sb, nelec)
    ha, hb = hf_determinant(norb, nelec)
    fa = np.concatenate([fa, ha]); fb = np.concatenate([fb, hb])
    e_sqd = sqd_energy(h1e, eri, norb, nelec, fa, fb, ecore=ecore)

    valid = 100.0 * len(filter_by_particle_number(sa, sb, nelec)[0]) / max(len(sa), 1)
    res = {"device": args.device, "shots": args.shots, "n_2q_gates": int(n2q),
           "valid_config_pct": round(valid, 1),
           "n_unique_dets": int(len(np.unique(fa)) * len(np.unique(fb))),
           "E_SQD": e_sqd, "E_FCI": float(e_fci), "err_vs_FCI": e_sqd - float(e_fci)}
    os.makedirs(args.outdir, exist_ok=True)
    out = os.path.join(args.outdir, f"sqd_{args.device}_{args.shots}.json")
    json.dump(res, open(out, "w"), indent=2)
    print(json.dumps(res, indent=2)); print("wrote", out)


if __name__ == "__main__":
    main()
