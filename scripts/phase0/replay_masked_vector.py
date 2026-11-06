"""Fresh-process replay of a saved masked-solver vector (Stage 1 replay check).

Loads <vector>.npz (idx into the full grid, x, energy_eh, U, fcidump_sha256), rebuilds the
Hamiltonian from the hash-checked FCIDUMP rotated by the stored U, and evaluates with PySCF
direct_spin1.energy and spin_square0 on the embedded full vector, plus the masked projected residual.
Also re-checks that the support is configuration complete.

  python scripts/phase0/replay_masked_vector.py <manifest> <vector.npz> [...] --out <dir>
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
from chemistry.spinsafe.workflow import log, write_json  # noqa: E402
from chemistry.teacher.hamiltonian import load_fcidump, rotate  # noqa: E402
from chemistry.teacher.package import sha256_file  # noqa: E402
import json  # noqa: E402

REPLAY_TOL, RESIDUAL_TOL, S2_TOL = 1e-8, 1e-7, 1e-5


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest")
    ap.add_argument("vectors", nargs="+")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    from pyscf.fci import direct_spin1, spin_op
    os.makedirs(a.out, exist_ok=True)
    m = json.load(open(a.manifest))
    H = load_fcidump(m["fcidump"], m["fcidump_sha256"])
    n, ne = H["norb"], tuple(H["nelec"])
    A, B = completion.full_strings(n, ne)
    all_passed = True
    for path in a.vectors:
        t = time.time()
        Z = np.load(path)
        if str(Z["fcidump_sha256"]) != H["sha256"]:
            raise SystemExit(f"{path}: written for a different FCIDUMP")
        h, g = rotate(H, np.asarray(Z["U"]))
        idx, x = np.asarray(Z["idx"]), np.asarray(Z["x"])
        if not np.isfinite(x).all() or np.linalg.norm(x) == 0:
            raise ValueError("vector must have finite nonzero norm")
        if idx.ndim != 1 or x.shape != idx.shape or np.any(np.diff(idx) <= 0):
            raise ValueError("indices must be unique, sorted and aligned with coefficients")
        if np.any(idx < 0) or np.any(idx >= len(A) * len(B)):
            raise ValueError("vector index out of bounds")
        x = x / np.linalg.norm(x)
        full = np.zeros(len(A) * len(B))
        full[idx] = x
        full = full.reshape(len(A), len(B))
        e = float(direct_spin1.energy(h, g, full, n, ne) + H["ecore"])
        s2 = float(spin_op.spin_square0(full, n, ne)[0])
        mask = full != 0
        mask.ravel()[idx] = True
        op = MaskedHamiltonian(h, g, n, ne, mask, H["ecore"])
        d = op.diagnostics(full.ravel()[op.idx])
        closed = completion.is_spin_closed(mask, A, B)
        rec = dict(vector=os.path.abspath(path), vector_sha256=sha256_file(path), dimension=int(idx.size),
                   recorded_energy_eh=float(Z["energy_eh"]), pyscf_energy_eh=e, delta_eh=e - float(Z["energy_eh"]),
                   pyscf_s2=s2, physical_residual_eh=d["physical_residual_eh"], masked_energy_eh=d["energy_eh"],
                   support_spin_closed=closed)
        checks = dict(replay=abs(rec["delta_eh"]) < REPLAY_TOL, physical_residual=rec["physical_residual_eh"] < RESIDUAL_TOL,
                      singlet=abs(s2) < S2_TOL, masked_vs_pyscf=abs(d["energy_eh"] - e) < REPLAY_TOL, spin_closed=closed)
        rec.update(checks=checks, stage1_pass=all(checks.values()),
                   tolerances=dict(replay_eh=REPLAY_TOL, residual_eh=RESIDUAL_TOL, s2=S2_TOL), wall_s=time.time() - t)
        out = os.path.join(a.out, os.path.basename(path).replace(".npz", ".replay.json"))
        write_json(out, rec)
        all_passed = all_passed and rec["stage1_pass"]
        log(os.path.basename(path), "E", e, "dE", rec["delta_eh"], "S2", s2, "res", d["physical_residual_eh"],
            "PASS" if rec["stage1_pass"] else "FAIL", checks)
    if not all_passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
