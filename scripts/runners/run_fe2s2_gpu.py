import os
import sys
import json
import numpy as np
import qiskit
from qiskit import qpy
import cudaq

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "chemistry", "sqd"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "chemistry", "reduced"))

from cudaq_bridge import qiskit_to_cudaq
from sqd_recovery import score_recovery

def main():
    print("Loading 40-qubit 2Fe-2S circuit from QPY...")
    with open("results/historical/root_legacy/analysis_fe2s2/fe2s2_spanning_r1.qpy", "rb") as f:
        qc = qpy.load(f)[0]
        
    print(f"Loaded circuit with {qc.num_qubits} qubits.")
    
    # We must measure all qubits for CUDA-Q sampling
    qc_meas = qc.copy()
    qc_meas.measure_all()
    
    print("Checking circuit gates...")
    gates = set(inst.operation.name for inst in qc_meas.data)
    print(f"Gates present: {gates}")
    
    tqc = qc_meas
    
    print("Building CUDA-Q AST Kernel...")
    kernel = qiskit_to_cudaq(tqc)
    
    print("Setting CUDA-Q target to tensornet-mps (GPU) with max_bond_dimension=256...")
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
    
    print(f"Successfully sampled {len(shots_arr)} shots on 2Fe-2S using tensornet-mps!")
    
    # Let's save the raw shots
    out_dir = "results/historical/root_legacy/analysis_fe2s2/gpu_mps_results"
    os.makedirs(out_dir, exist_ok=True)
    np.save(os.path.join(out_dir, "raw_shots.npy"), shots_arr)
    print(f"Saved raw shots to {out_dir}/raw_shots.npy")

if __name__ == "__main__":
    main()
