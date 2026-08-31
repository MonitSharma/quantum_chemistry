import os
import sys
import numpy as np
import qiskit
import cudaq

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "chemistry", "sqd"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "chemistry", "reduced"))

from cudaq_bridge import qiskit_to_cudaq
from lucj_to_guppy import lucj_qiskit_circuit
from lucj import build_lucj

def main():
    print("Loading 56-qubit N2 parameters from NPZ...")
    data = np.load("results/historical/root_legacy/analysis_56q/n2_56q_real.npz")
    
    norb = int(data["norb"])
    nelec = tuple(data["nelec"])
    spanning_pairs = data["spanning_pairs"].tolist()
    
    print(f"Building 56-qubit Qiskit circuit for {norb} orbitals, {nelec} electrons...")
    # The 56q spanning ansatz uses reps=1, because 56q is too large for more.
    # Actually, let's just build it using the standard Spanning-Ansatz
    op = build_lucj(
        norb=norb,
        nelec=nelec,
        reps=1,
        alpha=0.0,
        beta=0.0,
        t1=data["t1"],
        t2=data["t2"],
        pairs=spanning_pairs
    )
    
    qc = lucj_qiskit_circuit(op, norb, nelec)
    
    print(f"Built Qiskit circuit with {qc.num_qubits} qubits.")
    
    # We must measure all qubits for CUDA-Q sampling
    qc_meas = qc.copy()
    qc_meas.measure_all()
    
    print("Checking circuit gates...")
    gates = set(inst.operation.name for inst in qc_meas.data)
    print(f"Gates present: {gates}")
    
    # if it only contains allowed gates, we don't need to transpile
    allowed = {'rx', 'ry', 'rz', 'cx', 'h', 'x', 'y', 'z', 's', 'sdg', 't', 'tdg', 'measure', 'barrier'}
    if not gates.issubset(allowed):
        print("Transpiling to CUDA-Q compatible basis gates...")
        tqc = qiskit.transpile(qc_meas, basis_gates=['rx', 'ry', 'rz', 'cx', 'h', 'x', 'y', 'z', 's', 'sdg', 't', 'tdg'])
    else:
        tqc = qc_meas
    
    print("Building CUDA-Q AST Kernel...")
    kernel = qiskit_to_cudaq(tqc)
    
    print("Setting CUDA-Q target to tensornet-mps (GPU)...")
    cudaq.set_target("tensornet-mps", max_bond_dimension=256)
    
    shots = 200
    print(f"Sampling {shots} shots...")
    result = cudaq.sample(kernel, shots_count=shots)
    
    arr = []
    for bitstring, count in result.items():
        bits = [int(b) for b in reversed(bitstring)]
        for _ in range(count):
            arr.append(bits)
            
    np.random.seed(42)
    np.random.shuffle(arr)
    shots_arr = np.asarray(arr, dtype=np.int8)
    
    print(f"Successfully sampled {len(shots_arr)} shots on N2 56q using tensornet-mps!")
    
    out_dir = "results/historical/root_legacy/analysis_56q/gpu_mps_results"
    os.makedirs(out_dir, exist_ok=True)
    np.save(os.path.join(out_dir, "raw_shots.npy"), shots_arr)
    print(f"Saved raw shots to {out_dir}/raw_shots.npy")

if __name__ == "__main__":
    main()
