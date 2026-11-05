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
from chemistry.teacher.hamiltonian import load_fcidump, teacher_hamiltonian  # noqa: E402
from chemistry.teacher.package import load_teacher  # noqa: E402

E_EXACT = -116.60560912042881
E_HIVQE = -116.6046821


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest")
    ap.add_argument("--basis", choices=["canonical", "natural"], required=True)
    ap.add_argument("--core", default="hf")
    ap.add_argument("--targets", required=True, help="comma list of final dimensions")
    ap.add_argument("--growth", type=float, default=2.0)
    ap.add_argument("--penalty", type=float, default=0.05)
    ap.add_argument("--tol", type=float, default=1e-8)
    ap.add_argument("--out", required=True)
    ap.add_argument("--label", default=None)
    a = ap.parse_args()
    t0 = time.time()
    os.makedirs(a.out, exist_ok=True)
    T = load_teacher(a.manifest)
    if a.basis == "natural":
        h, g, ecore, _ = teacher_hamiltonian(T)
    else:
        if a.core != "hf":
            raise SystemExit("teacher cores live in the natural basis; use --basis natural")
        H = load_fcidump(T.fcidump, T.fcidump_sha256)
        h, g, ecore = H["h1"], H["eri"], H["ecore"]
    lane = "deployable" if (a.basis == "canonical" and a.core == "hf") else "oracle"
    fs = FullSpace(h, g, T.norb, T.nelec, ecore)
    if a.core == "hf":
        core = fs.hf_mask()
    else:
        ctx = Context(T, h, g, ecore)
        m = ctx.mask(a.core)
        core, _ = completion.complete_mask(m, ctx.A, ctx.B)
        del ctx
    label = a.label or f"{a.basis}_{a.core.replace(':', '_')}"
    out = os.path.join(a.out, f"arm_a_{label}.json")
    report = dict(teacher=T.name, basis=a.basis, core=a.core, core_dimension=int(core.sum()), lane=lane,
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

    expand(fs, core, [int(float(x)) for x in a.targets.split(",")], growth=a.growth, penalty=a.penalty, tol=a.tol,
           log=None, on_step=on_step)
    report["wall_s"] = time.time() - t0
    write_json(out, report)
    log("wrote", out)


if __name__ == "__main__":
    main()
