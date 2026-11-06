"""WP0.1 gate: re-evaluate a teacher package in a fresh process and compare with its record.

Energy and <S^2> come from PySCF (direct_spin1.energy, spin_square0) on the teacher embedded in
the full grid; the projected residual on the teacher's own support comes from the masked
contract_2e operator of chemistry/spinsafe/solver.py. Neither shares code with psci, which
produced the Stage A records. Also reports whether the support is configuration complete.

  python scripts/phase0/validate_teacher.py results/phase0_teachers/<name>.json --out <dir>
"""
import argparse
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
import numpy as np  # noqa: E402

from chemistry.spinsafe import completion  # noqa: E402
from chemistry.spinsafe.solver import MaskedHamiltonian  # noqa: E402
from chemistry.spinsafe.workflow import Context, log, write_json  # noqa: E402
from chemistry.teacher.hamiltonian import teacher_hamiltonian  # noqa: E402
from chemistry.teacher.package import load_teacher  # noqa: E402

E_TOL, S2_TOL, R_TOL = 1e-8, 1e-8, 1e-9


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest")
    ap.add_argument("--out", required=True)
    ap.add_argument("--skip-residual", action="store_true", help="skip the support residual (one sigma)")
    a = ap.parse_args()
    from pyscf.fci import direct_spin1, spin_op
    t0 = time.time()
    os.makedirs(a.out, exist_ok=True)
    T = load_teacher(a.manifest)
    h, g, ecore, _ = teacher_hamiltonian(T)
    ctx = Context(T, h, g, ecore)
    log("loaded", T.name, "grid", T.C.shape, "norm", T.recorded["source_norm"])
    e = float(direct_spin1.energy(h, g, ctx.full, T.norb, T.nelec) + ecore)
    s2 = float(spin_op.spin_square0(ctx.full, T.norb, T.nelec)[0])
    rec = dict(manifest=os.path.abspath(a.manifest), name=T.name, lane=T.lane, source_norm=T.recorded["source_norm"],
               pyscf_energy_eh=e, pyscf_s2=s2, recorded=T.recorded)
    log("energy", e, "s2", s2)
    support = ctx.mask_support()
    rec["support_dimension"] = int(support.sum())
    if not a.skip_residual:
        op = MaskedHamiltonian(h, g, T.norb, T.nelec, support, ecore)
        d = op.diagnostics(ctx.full.ravel()[op.idx])
        rec.update(masked_energy_eh=d["energy_eh"], masked_s2=d["s2"], support_residual_eh=d["physical_residual_eh"])
        log("support residual", d["physical_residual_eh"])
    closed, stats = completion.complete_mask(support, ctx.A, ctx.B)
    rec.update(support_spin_closed=bool(np.array_equal(closed, support)), support_completed_dimension=int(closed.sum()),
               support_completion=stats)
    r = T.recorded
    checks = dict(energy=abs(e - r["energy_eh"]) < E_TOL)
    if r.get("s2_is_upper_bound"):
        checks["s2"] = s2 < max(r["s2"], S2_TOL)
    else:
        checks["s2"] = abs(s2 - r["s2"]) < S2_TOL
    if "masked_energy_eh" in rec:
        checks["masked_vs_pyscf_energy"] = abs(rec["masked_energy_eh"] - e) < E_TOL
        if "physical_residual_eh" in r:
            checks["support_residual"] = abs(rec["support_residual_eh"] - r["physical_residual_eh"]) < R_TOL
    rec.update(checks=checks, passed=all(checks.values()), tolerances=dict(energy_eh=E_TOL, s2=S2_TOL, residual_eh=R_TOL),
               wall_s=time.time() - t0)
    write_json(os.path.join(a.out, T.name + ".validation.json"), rec)
    log("passed" if rec["passed"] else "FAILED", checks)
    if not rec["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
