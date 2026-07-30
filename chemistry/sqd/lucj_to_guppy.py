"""LUCJ (ffsim) -> Guppy/HUGR emitter for Helios.

Bridge from the CCSD-seeded, correlation-screened LUCJ operator (chemistry/sqd/
lucj.py) to a Helios-native HUGR circuit:

    ffsim LUCJ op  ->  qiskit circuit (HF prep + UCJ)  ->  transpile to a
    Guppy-expressible gate set {rz,ry,rx,cx,x,h}  ->  emit Guppy source  ->  HUGR.

ffsim's Jordan-Wigner ordering is alpha-then-beta (qubits 0..norb-1 = alpha,
norb..2norb-1 = beta), matching sqd_core's "alpha_then_beta" convention. The
diagonal-Coulomb (number-number Jastrow) layers transpile through cx-rz-cx, which
the Helios compiler fuses back to native parameterized RZZ.
"""
from __future__ import annotations
import importlib.util
import os
import tempfile
import numpy as np

GUPPY_BASIS = ["rz", "ry", "rx", "cx", "x", "h"]  # all exist in guppylang.std.quantum


def lucj_qiskit_circuit(op, norb, nelec, opt_level=1):
    """HF-prep + LUCJ as a transpiled qiskit circuit over 2*norb qubits."""
    import ffsim.qiskit
    from qiskit import QuantumCircuit, transpile
    nq = 2 * norb
    qc = QuantumCircuit(nq)
    qc.append(ffsim.qiskit.PrepareHartreeFockJW(norb, nelec), range(nq))
    qc.append(ffsim.qiskit.UCJOpSpinBalancedJW(op), range(nq))
    return transpile(qc, basis_gates=GUPPY_BASIS, optimization_level=opt_level)


def _guppy_lines_from_qiskit(tqc):
    """Translate Qiskit radians to Guppy's half-turn ``angle`` values."""
    nq = tqc.num_qubits
    L = ["from guppylang import guppy",
         "from guppylang.std.quantum import qubit, cx, rz, ry, rx, x, h, measure",
         "from guppylang.std.angles import angle",
         "from guppylang.std.builtins import result", "",
         "@guppy", "def main() -> None:"]
    for i in range(nq):
        L.append(f"    q{i} = qubit()")
    for inst in tqc.data:
        name = inst.operation.name
        qs = [tqc.find_bit(q).index for q in inst.qubits]
        p = inst.operation.params
        if name in ("rz", "ry", "rx"):
            # Qiskit stores radians; guppylang.std.angles.angle(1) is pi radians.
            halfturns = float(p[0]) / np.pi
            L.append(f"    {name}(q{qs[0]}, angle({halfturns:.15g}))")
        elif name in ("x", "h"):
            L.append(f"    {name}(q{qs[0]})")
        elif name == "cx":
            L.append(f"    cx(q{qs[0]}, q{qs[1]})")
        elif name in ("barrier", "measure"):
            continue
        else:
            raise ValueError(f"gate {name} not in Guppy basis; add to transpile set")
    for i in range(nq):
        L.append(f'    result("q{i:02d}", measure(q{i}))')
    return "\n".join(L) + "\n", nq


def build_lucj_hugr(op, norb, nelec):
    """LUCJ operator -> compiled HUGR package (+ n_qubits, 2q-gate count)."""
    tqc = lucj_qiskit_circuit(op, norb, nelec)
    src, nq = _guppy_lines_from_qiskit(tqc)
    # Guppy introspects a real source file. A temporary file avoids dirtying or
    # racing on a shared generated file when checks run with different circuits.
    with tempfile.TemporaryDirectory(prefix="lucj-guppy-") as tmpdir:
        source_path = os.path.join(tmpdir, "generated_lucj_guppy.py")
        with open(source_path, "w") as f:
            f.write(src)
        spec = importlib.util.spec_from_file_location("_generated_lucj_guppy", source_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        hugr_package = mod.main.compile()
    n2q = sum(1 for i in tqc.data if i.operation.name == "cx")
    return hugr_package, nq, n2q, tqc


def validate_local(tqc, h1e, eri, norb, nelec, ecore, n_shots=4000, seed=1):
    """Sanity-check the LUCJ circuit + SQD on a LOCAL shot simulator (free, no Helios).
    Confirms the ansatz logic and angle conventions before spending HQC."""
    from qiskit import QuantumCircuit
    from pytket.extensions.qiskit import AerBackend
    from pytket.extensions.qiskit import qiskit_to_tk
    import sys
    sys.path.insert(0, os.path.dirname(__file__))
    from sqd_core import (bitstrings_to_ci_strs, filter_by_particle_number,
                          sqd_energy, hf_determinant)
    mc = tqc.copy(); mc.measure_all()
    circ = qiskit_to_tk(mc)
    backend = AerBackend()
    compiled = backend.get_compiled_circuit(circ)
    shots = np.asarray(backend.get_result(
        backend.process_circuit(compiled, n_shots=n_shots, seed=seed)).get_shots())
    sa, sb = bitstrings_to_ci_strs(shots, norb, order="alpha_then_beta")
    fa, fb = filter_by_particle_number(sa, sb, nelec)
    valid = 100.0 * len(fa) / max(len(sa), 1)
    ha, hb = hf_determinant(norb, nelec)
    fa = np.concatenate([fa, ha]); fb = np.concatenate([fb, hb])
    e = sqd_energy(h1e, eri, norb, nelec, fa, fb, ecore=ecore)
    return {"valid_pct": round(valid, 1),
            "n_unique_dets": int(len(np.unique(fa)) * len(np.unique(fb))),
            "E_SQD": e}
