"""Fresh-process replay of a retained 2Fe-2S product-space vector under the physical Hamiltonian.

Reads <basis>_<N>.npz (U, S, c) written by fe2s_exact_truncation.py or fe2s_control_ladder.py,
re-reads the hash-checked FCIDUMP, rotates it by U and evaluates, with no spin penalty:
  energy     <c|H|c>/<c|c> + ECORE in the product space S x S
  residual   ||(H_SS - E) c||, the physical projected residual
  S2         <S^2> of the normalized vector
With --pyscf the vector is also embedded in the full determinant space and checked with
PySCF direct_spin1.energy and spin_square, which do not share code with psci.

Acceptance (research/2fe2s/quantum/HELIOS_1_TRANSFER_PLAN.md, Stage 1): replay within 1e-8 Eh
of the recorded energy, physical projected residual < 1e-7 Eh, |S2| < 1e-5. A projected residual
is not a full-space residual or a ground-state bound. Writes <npz stem>.replay.json.
"""
import argparse, json, os, time
import numpy as np

from fe2s_common import load_hamiltonian, log, peak_rss_gib, physical_residual, rotate, sha256
from psci import ProductSpace

REPLAY_TOL, RESIDUAL_TOL, S2_TOL = 1e-8, 1e-7, 1e-5


def replay(path, H, pyscf_check=False):
    t = time.time()
    Z = np.load(path)
    U, S, c = Z["U"], Z["S"], np.ascontiguousarray(Z["c"], dtype=np.float64)
    recorded = float(Z["energy_eh"]) if "energy_eh" in Z.files else None
    if "fcidump_sha256" in Z.files and str(Z["fcidump_sha256"]) != H["sha256"]:
        raise SystemExit(f"{path}: vector was written for FCIDUMP {Z['fcidump_sha256']}, not {H['sha256']}")
    n, ne = H["n"], H["nelec"]
    h, g = rotate(H, U)
    P = ProductSpace(h, g, n, ne, S, S, ecore=H["ecore"])
    nrm = float(np.linalg.norm(c))
    x = c / nrm
    e = float(np.vdot(x, P.sigma(x)) + H["ecore"])
    rec = dict(vector=os.path.abspath(path), vector_sha256=sha256(path), fcidump=H["path"],
               fcidump_sha256=H["sha256"], n_strings=int(len(S)), dimension=int(len(S)) ** 2, norm=nrm,
               replay_energy_eh=e, recorded_energy_eh=recorded,
               delta_eh=None if recorded is None else e - recorded,
               physical_residual=physical_residual(P, x), s2=float(P.s2(x)))
    if pyscf_check:
        from pyscf.fci import addons, cistring, direct_spin1, spin_op
        allS = cistring.make_strings(range(n), ne[0])
        pos = {int(s): i for i, s in enumerate(allS)}
        idx = np.array([pos[int(s)] for s in S])
        full = np.zeros((len(allS), len(allS)))
        full[np.ix_(idx, idx)] = x
        rec["pyscf_energy_eh"] = float(direct_spin1.energy(h, g, full, n, ne) + H["ecore"])
        rec["pyscf_s2"] = float(spin_op.spin_square0(full, n, ne)[0])
        canon = addons.transform_ci(full, ne, U.T)  # back to the FCIDUMP orbitals
        rec["pyscf_energy_fcidump_basis_eh"] = float(direct_spin1.energy(H["h1"], H["eri"], canon, n, ne) + H["ecore"])
    checks = dict(replay=rec["delta_eh"] is not None and abs(rec["delta_eh"]) < REPLAY_TOL,
                  physical_residual=rec["physical_residual"] < RESIDUAL_TOL, singlet=abs(rec["s2"]) < S2_TOL)
    if pyscf_check:
        checks["pyscf_energy"] = abs(rec["pyscf_energy_eh"] - e) < REPLAY_TOL
        checks["pyscf_fcidump_basis"] = abs(rec["pyscf_energy_fcidump_basis_eh"] - e) < REPLAY_TOL
    rec.update(checks=checks, readiness_pass=all(checks.values()),
               tolerances=dict(replay_eh=REPLAY_TOL, physical_residual_eh=RESIDUAL_TOL, s2=S2_TOL),
               wall_s=time.time() - t, peak_rss_gib=peak_rss_gib())
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("vectors", nargs="+", help="retained .npz files")
    ap.add_argument("--pyscf", action="store_true", help="also check in the full space with PySCF")
    ap.add_argument("--fcidump", default=None, help="testing only; skips the canonical hash check")
    a = ap.parse_args()
    H = load_hamiltonian(a.fcidump, None) if a.fcidump else load_hamiltonian()
    for path in a.vectors:
        rec = replay(path, H, a.pyscf)
        out = os.path.splitext(path)[0] + ".replay.json"
        json.dump(rec, open(out, "w"), indent=1)
        log(f"{os.path.basename(path)}: E={rec['replay_energy_eh']:.12f} dE={rec['delta_eh']} "
            f"r_phys={rec['physical_residual']:.2e} S2={rec['s2']:.2e} pass={rec['readiness_pass']}")


if __name__ == "__main__":
    main()
