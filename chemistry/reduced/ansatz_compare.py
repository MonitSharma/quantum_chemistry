"""Cheaper-ansatz study: SQD accuracy vs gate cost on the real 4Fe-4S reduced model.

The full LUCJ's dense orbital rotations cost ~7000 cx at 72q (~14 HQC/shot, ~170 shots).
For SQD what matters is *sampling the important determinants*, not the ansatz's own energy —
so a cheaper number-preserving ansatz that still samples well may win on the shot-limited
hardware. We compare, on the downfolded 4Fe-4S CAS(8o):

  full LUCJ (D1)  vs  reduced-rep LUCJ  vs  hardware-efficient brick-wall (cheap)

reporting (a) the 72q 2q-gate cost -> HQC/shot -> shots affordable per 2400 HQC, and
(b) the SQD energy (noisy + S-CORE) at matched shot counts on the reduced model.
All local/free.
"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "sqd"))
from downfold import downfold_fcidump
from lucj import build_lucj
from lucj_to_guppy import lucj_qiskit_circuit
from ansatz import build_correlated_ansatz              # brick-wall (pytket)
from sqd_core import bitstrings_to_ci_strs, filter_by_particle_number, sqd_energy, hf_determinant
from sqd_recovery import score_recovery
from pytket.extensions.qiskit import AerBackend, qiskit_to_tk
from pytket.passes import AutoRebase
from pytket.circuit import OpType

FCIDUMP = ("/Users/monitsharma/code_projects/qat/tracker/data/variational-problems/"
           "hamiltonians/4fe_4s/4fe_4s_54e_36o.fcidump")


def n2q_transpiled(tket_circ):
    c = tket_circ.copy()
    AutoRebase({OpType.ZZPhase, OpType.Rz, OpType.PhasedX}).apply(c)  # ~Helios native
    return c.n_2qb_gates()


def lucj_tket(t1, t2, norb, nelec, variant, n_reps):
    tqc = lucj_qiskit_circuit(build_lucj(t1, t2, norb, n_reps=n_reps, variant=variant)[0],
                              norb, nelec)
    return qiskit_to_tk(tqc)


def brick_tket(norb, nelec, depth):
    circ, _ = build_correlated_ansatz(norb, nelec, depth=depth, measure=False)
    return circ


def sample(tket_circ, n_shots, seed=1):
    c = tket_circ.copy()
    if not c.n_bits:
        c.measure_all()
    b = AerBackend(); comp = b.get_compiled_circuit(c)
    return np.asarray(b.get_result(b.process_circuit(comp, n_shots=n_shots, seed=seed)).get_shots())


def sqd_noisy(shots, s, noise=0.03, use_score=True, seed=0):
    rng = np.random.default_rng(seed)
    noisy = np.where(rng.random(shots.shape) < noise, 1 - shots, shots)
    if use_score:
        e, _, _ = score_recovery(noisy, s["h1e"], s["eri"], s["norb"], s["nelec"],
                                 ecore=s["ecore"], n_iter=3)
        return e
    sa, sb = bitstrings_to_ci_strs(noisy, s["norb"], order="alpha_then_beta")
    fa, fb = filter_by_particle_number(sa, sb, s["nelec"])
    ha, hb = hf_determinant(s["norb"], s["nelec"])
    fa = np.concatenate([fa, ha]); fb = np.concatenate([fb, hb])
    return sqd_energy(s["h1e"], s["eri"], s["norb"], s["nelec"], fa, fb, ecore=s["ecore"])


def hqc_per_shot(n2q, nq):
    return (10 * n2q + 5 * nq) / 5000.0  # rough H-series variable cost


def main():
    # reduced model (16q) for the SQD accuracy measurement
    s = downfold_fcidump(FCIDUMP, ncas=8, nelecas=8)
    norb, nelec = s["norb"], s["nelec"]; t1, t2 = s["t1"], s["t2"]
    print(f"4Fe-4S CAS(8o)=16q  FCI={s['e_fci']:.6f}   (72q cost projected separately)\n")

    # 72q gate counts (structure only, random t2)
    rng = np.random.default_rng(0)
    T2 = rng.normal(0, 0.01, (27, 27, 9, 9)); T1 = rng.normal(0, 0.01, (27, 9))
    def full72_n2q(kind, variant=None, nreps=None, depth=None):
        if kind == "lucj":
            tqc = lucj_qiskit_circuit(build_lucj(T1, T2, 36, n_reps=nreps, variant=variant)[0], 36, (27, 27))
            return n2q_transpiled(qiskit_to_tk(tqc))
        return n2q_transpiled(brick_tket(36, (27, 27), depth))

    specs = [("LUCJ-D1 r2", "lucj", "D1", 2, None, "D1", 2),
             ("LUCJ-D1 r1", "lucj", "D1", 1, None, "D1", 1),
             ("LUCJ-S  r1", "lucj", "S", 1, None, "S", 1),
             ("brick L=2", "brick", None, None, 2, None, None),
             ("brick L=4", "brick", None, None, 4, None, None),
             ("brick L=6", "brick", None, None, 6, None, None)]

    print(f"{'ansatz':>11} {'72q 2q':>7} {'HQC/sh':>7} {'shots/2400':>10} "
          f"{'16q 2q':>7} {'err@500':>9} {'err@2000':>9}  (mHa, noisy+S-CORE)")
    for name, kind, variant, nreps, depth, rv, rr in specs:
        n2q72 = full72_n2q(kind, variant, nreps, depth)
        hqc = hqc_per_shot(n2q72, 72); shots2400 = int(2400 / max(hqc, 1e-6))
        # reduced-model circuit + accuracy
        if kind == "lucj":
            tk = lucj_tket(t1, t2, norb, nelec, rv, rr)
        else:
            tk = brick_tket(norb, nelec, depth)
        n2q16 = n2q_transpiled(tk)
        clean = sample(tk, 2000)
        e500 = sqd_noisy(clean[:500], s); e2000 = sqd_noisy(clean[:2000], s)
        print(f"{name:>11} {n2q72:>7} {hqc:>7.1f} {shots2400:>10} {n2q16:>7} "
              f"{(e500-s['e_fci'])*1e3:>9.2f} {(e2000-s['e_fci'])*1e3:>9.2f}")


if __name__ == "__main__":
    main()
