"""SQD on Quantinuum Helios via **Nexus** (qnexus).

Helios is a Nexus-native device, so we submit through qnexus (NOT the legacy
`QuantinuumBackend.available_devices()`, which only lists old Quantinuum Systems
H1/H2). Flow: upload circuit -> compile for the device -> execute -> shots ->
SQD post-processing.

One-time login (opens a browser):  python -c "import qnexus; qnexus.login()"

    python run_helios.py --list                       # list Nexus devices
    python run_helios.py --device Helios-1SC           # FREE syntax-check on Helios
    python run_helios.py --device Helios-1E --shots 4000   # Helios emulator
    python run_helios.py --device Helios-1  --shots 2000 --max-cost 5   # hardware (credits!)

Devices you have: Helios-1E (emulator), Helios-1 (hardware), Helios-1SC (syntax
checker, free), plus H2-1E/H2-1/… . Emulator/hardware runs consume Nexus
resources — keep shots modest and validate on Helios-1SC / Helios-1E first.
"""
import os, sys, argparse, json
import numpy as np
from pyscf import gto, scf, mcscf, ao2mo
sys.path.insert(0, os.path.dirname(__file__))
from ansatz import build_correlated_ansatz
from sqd_core import (bitstrings_to_ci_strs, filter_by_particle_number,
                      sqd_energy, hf_determinant)
import qnexus as qnx

PROJECT = "mettleq-chem-sqd"


def get_active_space(bond=1.6, ncas=6, nelecas=6, basis="sto-3g"):
    mol = gto.M(atom=f"N 0 0 0; N 0 0 {bond}", basis=basis, spin=0, verbose=0)
    mf = scf.RHF(mol).run()
    mc = mcscf.CASCI(mf, ncas, nelecas); mc.kernel()
    h1e, ecore = mc.get_h1eff()
    eri = ao2mo.restore(1, mc.get_h2eff(), ncas)
    return mc.e_tot, h1e, eri, ecore, ncas, (nelecas // 2, nelecas // 2)


def list_devices():
    print("=== Nexus devices available to you ===")
    for d in qnx.devices.get_all():
        name = getattr(d, "device_name", None) or "?"
        if name and name != "?":
            print(f"  {name}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", default="Helios-1E")
    ap.add_argument("--shots", type=int, default=4000)
    ap.add_argument("--depth", type=int, default=2)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--compile-only", action="store_true",
                    help="upload + compile for the device (free), no execution")
    ap.add_argument("--max-cost", type=float, default=None, help="HQC cost guard")
    ap.add_argument("--outdir", default=os.path.join(os.path.dirname(__file__), "..", "..", "results"))
    args = ap.parse_args()

    if args.list:
        list_devices(); return

    project = qnx.projects.get_or_create(name=PROJECT)
    config = qnx.QuantinuumConfig(device_name=args.device)

    e_fci, h1e, eri, ecore, norb, nelec = get_active_space()
    circ, npar = build_correlated_ansatz(norb, nelec, depth=args.depth, seed=1)
    is_helios = args.device.lower().startswith("helios")

    if is_helios:
        # Helios runs QIR (HUGR/Guppy stack), NOT raw pytket. Rebase to standard
        # QIR gates (rx/ry/rz/rzz; no Quantinuum-only phasedx) and convert to QIR.
        # NOTE: pytket-qir currently emits __quantum__qis__read_result__body, which
        # the Helios checker rejects — the robust Helios path is a Guppy program.
        # See docs. This branch is kept for when that is resolved.
        from pytket.passes import AutoRebase
        from pytket.circuit import OpType
        from pytket.qir import pytket_to_qir
        from pytket.qir.conversion.api import QIRProfile, QIRFormat
        AutoRebase({OpType.ZZPhase, OpType.Rz, OpType.Rx, OpType.Ry}).apply(circ)
        qir_bytes = pytket_to_qir(circ, qir_format=QIRFormat.BINARY, profile=QIRProfile.ADAPTIVE)
        prog_ref = qnx.qir.upload(qir=qir_bytes, name="sqd_ansatz_qir", project=project)
        fmt = "QIR"
    else:
        # H1/H2 emulators & hardware accept pytket, but only in the Quantinuum
        # QIR-convertible gateset. Rebase the XXPhase/YYPhase hops to
        # {ZZPhase, PhasedX, Rz} (all supported) before upload.
        from pytket.passes import AutoRebase
        from pytket.circuit import OpType
        AutoRebase({OpType.ZZPhase, OpType.PhasedX, OpType.Rz}).apply(circ)
        prog_ref = qnx.circuits.upload(circuit=circ, name="sqd_ansatz", project=project)
        fmt = "pytket"
    print(f"device={args.device}  ansatz params={npar}  2q-gates={circ.n_2qb_gates()}  "
          f"depth={circ.depth()}  ({fmt})")
    if args.compile_only:
        print(f"{fmt} upload complete. Use --shots to execute."); return

    kwargs = dict(programs=[prog_ref], n_shots=[args.shots], backend_config=config,
                  name="sqd-exec", project=project, n_qubits=[circ.n_qubits])
    if args.max_cost is not None:
        kwargs["max_cost"] = [args.max_cost]
    results = qnx.execute(**kwargs)
    shots = np.asarray(results[0].get_shots())

    sa, sb = bitstrings_to_ci_strs(shots, norb, order="alpha_then_beta")
    fa, fb = filter_by_particle_number(sa, sb, nelec)
    valid = 100.0 * len(fa) / max(len(sa), 1)
    ha, hb = hf_determinant(norb, nelec)
    fa = np.concatenate([fa, ha]); fb = np.concatenate([fb, hb])
    e_sqd = sqd_energy(h1e, eri, norb, nelec, fa, fb, ecore=ecore)

    res = {"device": args.device, "shots": args.shots,
           "ansatz_2q_gates": int(circ.n_2qb_gates()),
           "valid_config_pct": round(valid, 1),
           "n_unique_dets": int(len(np.unique(fa)) * len(np.unique(fb))),
           "E_SQD": e_sqd, "E_FCI": float(e_fci), "err_vs_FCI": e_sqd - float(e_fci)}
    os.makedirs(args.outdir, exist_ok=True)
    out = os.path.join(args.outdir, f"sqd_{args.device}_{args.shots}.json")
    json.dump(res, open(out, "w"), indent=2)
    print(json.dumps(res, indent=2)); print("wrote", out)


if __name__ == "__main__":
    main()
