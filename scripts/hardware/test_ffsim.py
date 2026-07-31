import sys
import os
import numpy as np
import ffsim

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "chemistry", "sqd")))
from lucj import build_lucj

norb = 8
t1 = np.random.uniform(-0.1, 0.1, (norb, norb))
t2 = np.random.uniform(-0.1, 0.1, (norb, norb, norb, norb))
print("t1.shape:", t1.shape)

ansatz_op, _ = build_lucj(t1, t2, norb)
print("op.norb:", ansatz_op.norb)
gate = ffsim.qiskit.UCJOpSpinBalancedJW(ansatz_op)
print("gate.num_qubits:", gate.num_qubits)
print("ffsim version:", ffsim.__version__)
