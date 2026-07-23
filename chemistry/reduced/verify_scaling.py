"""Does the ansatz choice change with system size? (the key scaling test)

Tests the concern that a *random* brick-wall's edge is a small-system artifact: as the
determinant space grows (16q -> 24q -> 28q), does random sampling degrade relative to a
**correlation-informed** ansatz (LUCJ, or a brick-wall with hops on the correlated pairs)?

For each downfolded 4Fe-4S size, compare at matched shots (noisy + S-CORE):
  LUCJ-D1        (chemistry-informed, expensive)
  brick random   (cheap, uninformed)
  brick MI-guided(cheap, informed — hops on reduced-basis correlated pairs)

If random degrades faster than MI-guided as size grows, the correlation-aware brick-wall
is the right campaign ansatz (cheap AND informed). All local/free.
"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "sqd"))
from downfold import downfold_fcidump
from lucj import build_lucj, _coupling_importance
from lucj_to_guppy import lucj_qiskit_circuit
from ansatz import build_correlated_ansatz
from sqd_recovery import score_recovery
from pytket.extensions.qiskit import AerBackend, qiskit_to_tk
from pytket.passes import AutoRebase
from pytket.circuit import OpType

FCIDUMP = ("/Users/monitsharma/code_projects/qat/tracker/data/variational-problems/"
           "hamiltonians/4fe_4s/4fe_4s_54e_36o.fcidump")


def n2q(tk):
    c = tk.copy(); AutoRebase({OpType.ZZPhase, OpType.Rz, OpType.PhasedX}).apply(c)
    return c.n_2qb_gates()


def sample_sqd(tk, s, nshots, noise=0.03, seed=1):
    c = tk.copy()
    if not c.n_bits:
        c.measure_all()
    b = AerBackend(); comp = b.get_compiled_circuit(c)
    shots = np.asarray(b.get_result(b.process_circuit(comp, n_shots=nshots, seed=seed)).get_shots())
    rng = np.random.default_rng(0)
    noisy = np.where(rng.random(shots.shape) < noise, 1 - shots, shots)
    e, _, _ = score_recovery(noisy, s["h1e"], s["eri"], s["norb"], s["nelec"],
                             ecore=s["ecore"], n_iter=3)
    return e


def corr_pairs(t1, t2, norb, k):
    M = _coupling_importance(t1, t2, norb)
    iu = np.triu_indices(norb, k=1)
    order = np.argsort(M[iu])[::-1][:k]
    return [(int(iu[0][t]), int(iu[1][t])) for t in order]


def main():
    shots = 2000
    print(f"4Fe-4S downfolded, SQD (noisy 0.03 + S-CORE), {shots} shots\n")
    print(f"{'size':>7} {'ansatz':>14} {'2q@size':>8} {'err_mHa':>9}")
    for ncas in (8, 12, 14):
        s = downfold_fcidump(FCIDUMP, ncas=ncas, nelecas=ncas)
        norb, nelec, t1, t2 = s["norb"], s["nelec"], s["t1"], s["t2"]
        nq = 2 * norb
        variants = [
            ("LUCJ-D1 r2", qiskit_to_tk(lucj_qiskit_circuit(
                build_lucj(t1, t2, norb, n_reps=2, variant="D1")[0], norb, nelec))),
            ("brick random L6", build_correlated_ansatz(norb, nelec, depth=6, measure=False)[0]),
            ("brick MI L6", build_correlated_ansatz(
                norb, nelec, depth=6, measure=False,
                hop_pairs=corr_pairs(t1, t2, norb, max(norb, 8)))[0]),
        ]
        for name, tk in variants:
            e = sample_sqd(tk, s, shots)
            print(f"{nq:>4}q   {name:>14} {n2q(tk):>8} {(e-s['e_fci'])*1e3:>9.2f}")
        print(f"        (FCI={s['e_fci']:.6f})")


if __name__ == "__main__":
    main()
