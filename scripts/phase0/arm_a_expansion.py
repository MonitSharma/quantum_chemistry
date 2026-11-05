"""Arm A baseline: spin-complete Hamiltonian-driven expansion from a core (chemistry/spinsafe/expansion.py).

Cores
  hf             lowest-diagonal determinant of the chosen basis
  shots:T:s      completed distinct determinants of T ideal shots from the teacher (natural basis only)
  top:K          completed top-K teacher determinants (natural basis only)
Basis
  canonical      FCIDUMP orbitals (U = I); with core hf this run uses no teacher information: deployable lane
  natural        the teacher's natural orbitals (from the exact vector): oracle lane

  python scripts/phase0/arm_a_expansion.py <manifest> --basis canonical --core hf --targets 2269851 --out <dir>
"""
import argparse
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
import numpy as np  # noqa: E402

from chemistry.spinsafe import completion  # noqa: E402
from chemistry.spinsafe.expansion import FullSpace, expand  # noqa: E402
from chemistry.spinsafe.workflow import Context, gate, log, write_json  # noqa: E402
from chemistry.teacher.hamiltonian import load_fcidump, rotate, teacher_hamiltonian  # noqa: E402
from chemistry.teacher.package import load_teacher, sha256_file  # noqa: E402

E_EXACT = -116.60560912042881
E_HIVQE = -116.6046821


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest")
    ap.add_argument("--basis", required=True,
                    help="canonical | natural (teacher NOs, oracle) | file:<npz with U> (e.g. dmrg_natural_orbitals.py)")
    ap.add_argument("--core", default="hf")
    ap.add_argument("--targets", required=True, help="comma list of final dimensions")
    ap.add_argument("--growth", type=float, default=2.0)
    ap.add_argument("--penalty", type=float, default=0.05)
    ap.add_argument("--tol", type=float, default=1e-8)
    ap.add_argument("--out", required=True)
    ap.add_argument("--label", default=None)
    ap.add_argument("--max-csr-gib", type=float, default=64.0,
                    help="largest CSR operator allowed; bigger spaces use the full-grid solver")
    ap.add_argument("--save-final", action="store_true",
                    help="save the last state for scripts/phase0/replay_masked_vector.py")
    a = ap.parse_args()
    t0 = time.time()
    os.makedirs(a.out, exist_ok=True)
    T = load_teacher(a.manifest)
    basis_record = None
    core_sha_expected = T.fcidump_sha256
    if a.basis == "natural":
        h, g, ecore, _ = teacher_hamiltonian(T)
    else:
        if not (a.core == "hf" or a.core.startswith("file:")):
            raise SystemExit("teacher cores live in the natural basis; use --basis natural")
        H = load_fcidump(T.fcidump, T.fcidump_sha256)
        h, g, ecore = H["h1"], H["eri"], H["ecore"]
        if a.basis.startswith("file:"):
            Zb = np.load(a.basis[5:])
            if str(Zb["fcidump_sha256"]) != T.fcidump_sha256:
                raise SystemExit("basis file was built from a different FCIDUMP")
            U = np.asarray(Zb["U"])
            h, g = rotate(H, U)
            core_sha_expected = str(Zb["rotated_fcidump_sha256"])
            basis_record = dict(path=os.path.abspath(a.basis[5:]), sha256=sha256_file(a.basis[5:]),
                                rotated_fcidump_sha256=core_sha_expected)
        elif a.basis != "canonical":
            raise SystemExit("unknown basis")
    deployable_core = a.core == "hf" or a.core.startswith("file:")
    lane = "deployable" if (a.basis != "natural" and deployable_core) else "oracle"
    fs = FullSpace(h, g, T.norb, T.nelec, ecore)
    core_record = None
    if a.core == "hf":
        core = fs.hf_mask()
    elif a.core.startswith("file:"):
        # a determinant file in the run's orbitals (e.g. scripts/phase0/dmrg_core.py); completed here
        Z = np.load(a.core[5:])
        if str(Z["fcidump_sha256"]) != core_sha_expected:
            raise SystemExit("core file was built from a different FCIDUMP / orbital basis")
        m = completion.mask_from_determinants(Z["alpha"], Z["beta"], fs.A, fs.B)
        core, _ = completion.complete_mask(m, fs.A, fs.B)
        core_record = dict(path=os.path.abspath(a.core[5:]), sha256=sha256_file(a.core[5:]))
    else:
        ctx = Context(T, h, g, ecore)
        m = ctx.mask(a.core)
        core, _ = completion.complete_mask(m, ctx.A, ctx.B)
        del ctx
    btag = os.path.splitext(os.path.basename(a.basis))[0] if a.basis.startswith('file:') else a.basis
    label = a.label or f"{btag}_{os.path.splitext(os.path.basename(a.core))[0] if a.core.startswith('file:') else a.core.replace(':', '_')}"
    out = os.path.join(a.out, f"arm_a_{label}.json")
    report = dict(teacher=T.name, basis=a.basis, core=a.core, core_file=core_record, basis_file=basis_record, core_dimension=int(core.sum()), lane=lane,
                  args=vars(a), method="EN-scored spin-complete pattern growth, exact full-space residual", steps=[])

    def on_step(rec):
        rec["gap_to_exact_meh"] = 1e3 * (rec["energy_eh"] - E_EXACT)
        rec["gap_to_hivqe_meh"] = 1e3 * (rec["energy_eh"] - E_HIVQE)
        rec["pt2_gap_to_exact_meh"] = 1e3 * (rec["energy_plus_pt2_eh"] - E_EXACT)
        rec["gate"] = gate(rec)
        report["steps"].append(rec)
        report["wall_s"] = time.time() - t0
        write_json(out, report)
        log(label, f"dim {rec['dimension']} E-exact {rec['gap_to_exact_meh']:.4f} mEh  E+PT2-exact "
                   f"{rec['pt2_gap_to_exact_meh']:.4f} mEh  S2 {rec['s2']:.1e} res {rec['physical_residual_eh']:.1e} "
                   f"backend {rec['backend']} {rec['step_wall_s']:.0f}s")

    _, mask, x_last = expand(fs, core, [int(float(x)) for x in a.targets.split(",")], growth=a.growth,
                             penalty=a.penalty, tol=a.tol, log=None, on_step=on_step,
                             max_bytes=int(a.max_csr_gib * 2 ** 30))
    if a.save_final:
        if a.basis == "natural":
            U_run = T.U
        elif a.basis.startswith("file:"):
            U_run = U
        else:
            U_run = np.eye(T.norb)
        idx = np.flatnonzero(mask.ravel())
        npz = os.path.join(a.out, f"arm_a_{label}.final.npz")
        np.savez(npz, idx=idx, x=x_last[idx], energy_eh=report["steps"][-1]["energy_eh"],
                 fcidump_sha256=T.fcidump_sha256, U=U_run, norb=T.norb, nelec=np.array(T.nelec))
        report["final_vector"] = dict(path=os.path.abspath(npz), sha256=sha256_file(npz), dimension=int(idx.size))
    report["wall_s"] = time.time() - t0
    write_json(out, report)
    log("wrote", out)


if __name__ == "__main__":
    main()
