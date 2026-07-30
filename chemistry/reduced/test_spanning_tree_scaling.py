"""Does the spanning tree ansatz scale with system size?

Tests if the sparse spanning tree ansatz (which performs well on 16q)
collapses at 24q and 28q like the random brick-wall did, or scales gracefully
like full LUCJ.
"""
import os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SQD_DIR = os.path.join(HERE, "..", "sqd")
sys.path.insert(0, HERE)
sys.path.insert(0, SQD_DIR)

from downfold import downfold_fcidump
from lucj import build_lucj, _coupling_importance
from lucj_to_guppy import lucj_qiskit_circuit
from sqd_recovery import score_recovery
from pytket.extensions.qiskit import AerBackend, qiskit_to_tk
from pytket.passes import AutoRebase
from pytket.circuit import OpType
from evaluate_4fe4s_candidates import complementary_trees, interaction_pairs

FCIDUMP = "/mnt/c/Users/monitsharma/Downloads/SMU-Quantum-Repos/qat-peaked-p11-p12/quantum-advantage-tracker.github.io-main/data/variational-problems/hamiltonians/4fe_4s/4fe_4s_54e_36o.fcidump"

def n2q(tk):
    c = tk.copy()
    AutoRebase({OpType.ZZPhase, OpType.Rz, OpType.PhasedX}).apply(c)
    return c.n_2qb_gates()

def sample_sqd(tk, s, nshots, noise=0.03, seed=1):
    c = tk.copy()
    if not c.n_bits:
        c.measure_all()
    b = AerBackend()
    comp = b.get_compiled_circuit(c)
    shots = np.asarray(b.get_result(b.process_circuit(comp, n_shots=nshots, seed=seed)).get_shots())
    rng = np.random.default_rng(0)
    noisy = np.where(rng.random(shots.shape) < noise, 1 - shots, shots)
    e, _, _ = score_recovery(noisy, s["h1e"], s["eri"], s["norb"], s["nelec"],
                             ecore=s["ecore"], spin_sq=0.0, n_iter=3, seed=seed)
    return e

def main():
    shots = 2000
    print(f"4Fe-4S downfolded scaling test, SQD (noisy 0.03 + S-CORE), {shots} shots\n")
    print(f"{'size':>7} {'ansatz':>18} {'2q@size':>8} {'err_mHa':>9}")
    
    for ncas in (8, 12, 14):
        s = downfold_fcidump(FCIDUMP, ncas=ncas, nelecas=ncas)
        norb, nelec, t1, t2 = s["norb"], s["nelec"], s["t1"], s["t2"]
        nq = 2 * norb
        
        # 1. LUCJ-D1 r2
        lucj_op, _ = build_lucj(t1, t2, norb, n_reps=2, variant="D1")
        tk_lucj = qiskit_to_tk(lucj_qiskit_circuit(lucj_op, norb, nelec))
        
        # 2. Spanning Tree r1
        mi = _coupling_importance(t1, t2, norb)
        tree = complementary_trees(mi, count=1)[0]
        pairs = interaction_pairs(tree, norb)
        tree_op, _ = build_lucj(t1, t2, norb, n_reps=1, interaction_pairs=pairs)
        tk_tree_r1 = qiskit_to_tk(lucj_qiskit_circuit(tree_op, norb, nelec))

        # 3. Spanning Tree r2
        tree_op_r2, _ = build_lucj(t1, t2, norb, n_reps=2, interaction_pairs=pairs)
        tk_tree_r2 = qiskit_to_tk(lucj_qiskit_circuit(tree_op_r2, norb, nelec))
        
        variants = [
            ("LUCJ-D1 r2", tk_lucj),
            ("SpanningTree r1", tk_tree_r1),
            ("SpanningTree r2", tk_tree_r2),
        ]
        
        for name, tk in variants:
            e = sample_sqd(tk, s, shots)
            print(f"{nq:>4}q   {name:>18} {n2q(tk):>8} {(e-s['e_fci'])*1e3:>9.2f}")
        print(f"        (FCI={s['e_fci']:.6f})\n")

if __name__ == "__main__":
    main()
